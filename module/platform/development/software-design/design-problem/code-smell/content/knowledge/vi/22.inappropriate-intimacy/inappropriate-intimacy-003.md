# Nhận diện lớp đôi thường phải sửa đồng thời vì hiểu quá nhiều về nhau

## Mục tiêu bài học

Trong chương **Phụ thuộc chi tiết nội bộ**, một dấu hiệu của **Inappropriate Intimacy** là hai lớp thường xuyên truy cập và điều khiển **cấu trúc bên trong của nhau**, đến mức mỗi thay đổi nhỏ về cách một lớp lưu dữ liệu hoặc thực thi bất biến đều buộc lớp còn lại sửa theo. Hai lớp dường như có trách nhiệm riêng, nhưng thực tế chúng phải cùng hiểu những field, thứ tự cập nhật, điều kiện hợp lệ và ngoại lệ của đối phương.

Đây là một dạng **code smell**, không phải kết luận chắc chắn rằng thiết kế sai. Hai lớp tham gia cùng một nghiệp vụ đương nhiên có thể cần phối hợp; có những hợp đồng, port, adapter và quan hệ domain hợp lý. Vấn đề cần điều tra là: **lớp A chỉ sử dụng hành vi công khai có ý nghĩa của B, hay phải hiểu B đang lưu gì và phải sửa B như thế nào?** Và điều tương tự có xảy ra theo chiều ngược lại không?

Bài học thuộc phạm vi nhận diện các dấu hiệu **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** và những phụ thuộc thiết kế liên quan. Ta sẽ kiểm tra bằng ngữ cảnh, lịch sử thay đổi, test, ma trận trách nhiệm và bằng chứng runtime, rồi chọn refactoring đúng phạm vi thay vì tự động gộp hai lớp hoặc di chuyển mọi method.

Sau bài học, bạn có thể:

- Nhận diện **hai lớp biết quá nhiều chi tiết của nhau** qua các đường đọc/ghi field, getter chain, callback, tham chiếu hai chiều và kiểm tra trạng thái lặp.
- Phân biệt **phối hợp hợp lệ qua hợp đồng** với **phụ thuộc vào cách triển khai nội bộ**.
- Đánh giá dấu hiệu hai lớp **thường phải sửa đồng thời**, nhưng không nhầm tương quan commit với nguyên nhân thiết kế.
- Lập bản đồ **dữ liệu, bất biến, quyền sở hữu và giao dịch** trước khi chọn ranh giới mới.
- Cân nhắc có điều kiện **Encapsulate Field, Move Method, Extract Class, Hide Delegate, Introduce Domain Service/Coordinator, Merge Classes** hoặc giữ hai lớp riêng.
- Bảo vệ hành vi và tính nhất quán bằng **unit test, characterization test, contract/integration test** và kiểm chứng các đường lỗi.
- Nhận ra rủi ro khi refactoring tạo **God Class, circular dependency, sai transaction boundary hoặc trạng thái không đồng bộ**.

## 1. Inappropriate Intimacy là gì?

Một cách diễn đạt thực tế:

> Hai lớp có **sự thân mật không phù hợp** khi chúng phụ thuộc vào những chi tiết mà lớp còn lại lẽ ra phải tự quản lý, khiến ranh giới trách nhiệm mất tác dụng.

Những dấu hiệu thường gặp:

1. Lớp A đọc nhiều field bên trong B để **tự suy ra** B có hợp lệ hoặc đang ở trạng thái nào.
2. Lớp A sửa trực tiếp nhiều field của B theo một thứ tự phải nhớ chính xác.
3. Lớp B cũng đọc/sửa các field của A để hoàn thành phần việc của mình.
4. Một bất biến nằm **một nửa trong A, một nửa trong B** mà không có nơi sở hữu điều kiện toàn cục.
5. Đổi tên field, thay biểu diễn state hoặc thêm một trạng thái mới ở A khiến method của B phải đổi dù **hợp đồng nghiệp vụ bên ngoài không đổi**.
6. Test của A thường phải dựng nội bộ B và test B phải dựng nội bộ A, chỉ để kiểm những hành vi nhỏ.
7. Hai lớp import lẫn nhau hoặc phụ thuộc vòng qua interface/type/helper.
8. Comment có kiểu “khi đổi field này, nhớ sửa method X ở lớp kia”.

### Không chỉ là số lần gọi method

Đọc `course.getTitle()` để hiển thị tên khóa học không nhất thiết là smell. Gọi `inventory.reserveSeat(enrollmentRef)` cũng có thể là một hợp tác đúng trách nhiệm.

Ngược lại, một lời gọi như `inventory.getInternalReservationMap().set(id, true)` có thể là dấu hiệu mạnh dù chỉ xuất hiện **một lần**, bởi nó cho phép caller điều khiển dữ liệu nội bộ mà không thông qua bất biến của inventory.

**Sự khác biệt nằm ở mức hiểu biết và quyền thay đổi**, không chỉ ở số lời gọi.

## 2. Ba mức phụ thuộc cần phân biệt

| Mức | Ví dụ | Nhận định |
| --- | --- | --- |
| **Hợp đồng có nghĩa** | `inventory.reserve(ref)`, trả thành công hoặc lỗi được định nghĩa | Có thể là collaboration hợp lý |
| **Phụ thuộc vào cấu trúc** | `inventory.remainingSeats -= 1` và `inventory.reservedIds.add(id)` | Đáng điều tra vì caller nắm cấu trúc và trình tự cập nhật |
| **Phụ thuộc hai chiều vào nội bộ** | Enrollment sửa field inventory; inventory lại sửa trực tiếp status của enrollment | Tín hiệu Inappropriate Intimacy mạnh, có nguy cơ bất biến phân tán |

Một lớp có nhiều dependency vẫn có thể ổn nếu nó đóng vai trò **application service điều phối**. Một lớp có ít dependency vẫn có thể thiết kế kém nếu những dependency đó làm lộ dữ liệu bên trong một cách không cần thiết.

### Hợp đồng công khai không đồng nghĩa nội bộ bị an toàn

Dù field được khai báo `public` hoặc một getter là `public`, nó chưa chắc là **hợp đồng nghiệp vụ phù hợp**.

```ts
class SeatInventory {
  public remainingSeats = 10;
  public reservedIds = new Set<string>();
}

function reserveWithoutGuard(
  inventory: SeatInventory,
  enrollmentId: string
) {
  inventory.remainingSeats -= 1;
  inventory.reservedIds.add(enrollmentId);
}
```

Caller vừa phải nhớ **giảm số chỗ trống**, vừa phải nhớ **thêm ID vào tập đặt chỗ**, đồng thời tự kiểm số lượng còn lại và trường hợp đặt trùng. Hai thao tác công khai không bảo vệ một hành động nguyên tử về mặt domain.

Nếu chỉ thêm setter/getter cho từng field, kiến thức về trình tự cập nhật vẫn ở bên ngoài. **Encapsulation có ích khi API bảo vệ một hành vi và bất biến, không chỉ bọc field bằng method cùng tên.**

## 3. Ví dụ xuyên suốt: lớp ghi danh và lớp quản lý số chỗ học

Giả sử một nền tảng học trực tuyến có khóa học giới hạn số học viên. Theo **quy tắc minh họa**:

1. Mỗi ghi danh bắt đầu ở trạng thái `PENDING`.
2. Xác nhận ghi danh chuyển `PENDING → CONFIRMED` và giữ **đúng một chỗ** trong inventory của cùng khóa học.
3. Hủy ghi danh đã xác nhận chuyển `CONFIRMED → CANCELLED` và trả lại chỗ đã giữ.
4. Không được giữ chỗ khi số chỗ còn lại bằng 0.
5. Không giữ hai chỗ cho cùng một mã ghi danh.
6. Số chỗ còn lại không âm và không vượt sức chứa.
7. Các thay đổi của ghi danh và inventory phải **nhất quán** với nhau khi giao dịch hoàn tất.

Đây là một ví dụ rút gọn để phân tích trách nhiệm; trong hệ thống thật có thể có thêm thanh toán, waitlist, giữ chỗ tạm, hết hạn và hủy do nhà cung cấp. Không tự áp dụng các quy tắc minh họa như chính sách sản phẩm thực tế.

### 3.1. Thiết kế ban đầu: hai lớp tự sửa nội bộ của nhau

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  public status: EnrollmentStatus = "PENDING";
  public hasSeat = false;

  constructor(
    public readonly id: string,
    public readonly courseId: string
  ) {}

  confirm(inventory: SeatInventory): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (inventory.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (inventory.remainingSeats <= 0) {
      throw new Error("NO_AVAILABLE_SEATS");
    }
    if (inventory.reservedEnrollmentIds.has(this.id)) {
      throw new Error("ALREADY_RESERVED");
    }

    // Enrollment biết chi tiết lưu trữ của SeatInventory.
    inventory.remainingSeats -= 1;
    inventory.reservedEnrollmentIds.add(this.id);

    this.hasSeat = true;
    this.status = "CONFIRMED";
  }
}

class SeatInventory {
  public readonly reservedEnrollmentIds = new Set<string>();

  constructor(
    public readonly courseId: string,
    public remainingSeats: number
  ) {}

  cancelEnrollment(enrollment: Enrollment): void {
    if (enrollment.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.status !== "CONFIRMED"
        || !enrollment.hasSeat) {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (!this.reservedEnrollmentIds.has(enrollment.id)) {
      throw new Error("RESERVATION_NOT_FOUND");
    }

    // SeatInventory biết và chỉnh các field của Enrollment.
    this.reservedEnrollmentIds.delete(enrollment.id);
    this.remainingSeats += 1;
    enrollment.hasSeat = false;
    enrollment.status = "CANCELLED";
  }
}
```

Mã trên cố ý cho phép **truy cập trực tiếp vào dữ liệu mutable** để minh họa smell. Nó cũng chưa giải quyết transaction, concurrency, đồng bộ khi lỗi hoặc việc phục hồi đối tượng từ database.

### 3.2. Ai đang biết điều gì?

| Lớp | Lẽ ra cần biết | Thực tế đang biết thêm |
| --- | --- | --- |
| `Enrollment` | ID, khóa học, trạng thái, transition hợp lệ | Số chỗ còn lại, tên Set lưu reservation, cách cập nhật hai field của inventory |
| `SeatInventory` | Khóa học, số chỗ, tập reservation và quy tắc giữ/trả | Trạng thái của enrollment, cờ `hasSeat` và thứ tự cập nhật trạng thái |
| Caller bên ngoài | Yêu cầu xác nhận/hủy | Có thể sửa trực tiếp mọi field `public` và vượt qua hai method trên |

Hai class có một hợp đồng nghiệp vụ chung là **giữ chỗ nhất quán với trạng thái ghi danh**, nhưng không có **một ranh giới đủ rõ** bảo vệ trách nhiệm riêng và quyết định phối hợp.

### 3.3. Rủi ro dễ bị che giấu

- Caller gọi trực tiếp `inventory.remainingSeats--` nhưng quên thêm ID vào Set.
- Caller đổi `enrollment.status = "CONFIRMED"` mà không giữ chỗ.
- Một lần bổ sung trạng thái `WAITLISTED` khiến cả hai lớp phải biết điều kiện mới.
- Nếu thêm chính sách “mỗi ghi danh chỉ được giữ một chỗ ở một loại lớp”, hai bên có thể diễn giải khác nhau.
- Nếu thao tác ghi inventory thành công nhưng ghi enrollment thất bại, hệ thống có thể tồn tại **chỗ đã giữ nhưng ghi danh chưa xác nhận**.
- Hai request xác nhận cùng lúc có thể cùng nhìn thấy “còn một chỗ” và cùng giữ, nếu không có cơ chế đồng bộ ở tầng lưu trữ.

Đó là lý do **không chỉ nhìn hai lớp rồi gộp lại**. Cần xác định bất biến thuộc lớp nào và bất biến nào **vượt qua ranh giới**.

## 4. Phụ thuộc hai chiều làm các thay đổi lan truyền như thế nào?

Giả sử có yêu cầu mới:

> “Khi một ghi danh được chuyển vào danh sách chờ, chưa được giữ chỗ. Khi xác nhận sau đó, mới giữ một chỗ. Hủy ghi danh đã xác nhận trả chỗ; hủy danh sách chờ không trả chỗ.”

Ta chưa bàn liệu chính sách này có thật; đây là kịch bản để đánh giá tác động.

Ở thiết kế ban đầu, nhóm có thể phải sửa:

- `Enrollment.status` để thêm `WAITLISTED`.
- Điều kiện trong `Enrollment.confirm`.
- Điều kiện trong `SeatInventory.cancelEnrollment`.
- Cờ `Enrollment.hasSeat` và những nơi đồng bộ với reservation ID.
- Các nơi tự gán trạng thái hoặc tự thay số chỗ trống.
- Các test vốn biết nội bộ `reservedEnrollmentIds` và `remainingSeats`.

Một thay đổi thuộc **vòng đời ghi danh** vô tình đòi hỏi inventory biết mọi trạng thái mới. Một thay đổi thuộc **cấu trúc reservation** lại buộc enrollment sửa theo.

```mermaid
flowchart LR
    E["Enrollment"] -->|"đọc/ghi remainingSeats, reservedIds"| I["SeatInventory"]
    I -->|"đọc/ghi status, hasSeat"| E
    E --> CE["Các caller xác nhận"]
    I --> CI["Các caller hủy"]
    CE --> R["Bất biến ghi danh + giữ chỗ"]
    CI --> R
```

Đường mũi tên hai chiều **không tự động chứng minh mọi thay đổi sẽ gây bug**. Nó cho thấy **đường phụ thuộc chi tiết** cần được kiểm tra bằng hành vi thực, test và lịch sử thay đổi.

### Co-change: cùng sửa không có nghĩa hai lớp luôn phải gộp

Hai file có thể cùng xuất hiện trong một commit vì:

- Cùng thay đổi hợp đồng nghiệp vụ thật.
- Một migration đổi schema trên diện rộng.
- Đổi tên hoặc format tự động.
- Một refactor tổng thể được chia thành nhiều module.
- Hai class thuộc cùng use case nhưng vẫn sở hữu trách nhiệm riêng.

Vì vậy, **co-change là tín hiệu**, không phải phép chứng minh. Cần đọc lý do và nội dung của các thay đổi có liên quan.

## 5. Cách kiểm chứng “lớp đôi thường phải sửa đồng thời”

Một bản ghi điều tra hữu ích nên tập trung vào **thay đổi có ý nghĩa**.

### 5.1. Lập bảng lịch sử giả định

| Lần thay đổi | Điều kiện/đặc tả nghiệp vụ thay đổi | Enrollment phải sửa? | SeatInventory phải sửa? | Tín hiệu |
| --- | --- | --- | --- | --- |
| C1 | Thêm trạng thái danh sách chờ | Có | Có | Có thể rò kiến thức về trạng thái |
| C2 | Thay `Set` bằng cấu trúc lưu reservation khác | Có | Có | Rò chi tiết triển khai inventory |
| C3 | Đổi cách tạo mã hiển thị ghi danh | Có | Không | Trách nhiệm tương đối độc lập |
| C4 | Đổi cách phân bổ chỗ theo nhóm học | Có thể | Có | Cần xác minh hợp đồng chung |
| C5 | Đổi tên file hàng loạt | Có | Có | **Không** phải bằng chứng nghiệp vụ |

Các dòng này là **tình huống giả định**, không phải thống kê một repository cụ thể. C1/C2 đáng điều tra hơn C5: chúng cho thấy thay đổi ở một trách nhiệm có thể kéo theo sửa **chi tiết** ở trách nhiệm khác.

### 5.2. Các câu hỏi đặt khi đọc commit

1. Một yêu cầu chỉ đổi **cách lưu dữ liệu** của B có khiến A phải chỉnh không?
2. Một thay đổi bất biến domain có bị **lặp điều kiện** ở cả A và B?
3. Những lần sửa đồng thời là để **đổi cùng hợp đồng thật**, hay do một lớp phải biết quá nhiều field của lớp kia?
4. Có bug từng xảy ra vì chỉ sửa A mà quên B không?
5. Các test có thất bại vì đổi **hành vi công khai**, hay vì đổi private field, constructor hoặc cấu trúc Set?
6. Nếu một nhóm khác sở hữu B, A có thể dùng contract ổn định mà không phải sửa theo nội bộ B không?

### 5.3. Một hồ sơ bằng chứng có thể review

```text
Ứng viên: Enrollment <-> SeatInventory
Quan sát:
  Enrollment ghi remainingSeats và reservedEnrollmentIds.
  SeatInventory ghi status và hasSeat của Enrollment.

Bất biến nghi bị phân tán:
  CONFIRMED <=> có reservation đúng khóa học;
  số chỗ trống không âm; mỗi enrollment tối đa một reservation.

Bằng chứng lịch sử:
  [các thay đổi nghiệp vụ có ý nghĩa, không tính format/migration hàng loạt]

Rủi ro:
  bỏ sót cập nhật; ghi trạng thái từng phần; concurrency; persistence.

Điều chưa rõ:
  transaction boundary, repository ownership, rollback,
  những caller ngoài module, chính sách WAITLISTED.

Quyết định tạm:
  kiểm tra contract + test trước khi đổi ownership.
```

**Không đặt ngưỡng chung kiểu “trên 60% commit cùng thay đổi thì gộp class”**. Tỉ lệ co-change còn phụ thuộc độ lớn mẫu, loại commit và cách tổ chức nhóm.

## 6. Phân tích bất biến và quyền sở hữu trước khi sửa

Cần phân biệt **bất biến nội bộ của từng đối tượng** với **bất biến xuyên đối tượng**.

| Điều kiện | Đối tượng có thể sở hữu | Bằng chứng phải có |
| --- | --- | --- |
| Một inventory không cho giữ quá sức chứa | `SeatInventory` | Capacity, reservation và logic thêm/xóa |
| Một mã ghi danh không được giữ hai lần | `SeatInventory` | Khóa duy nhất hoặc kiểm tra duplicate |
| `Enrollment` chỉ chuyển giữa các trạng thái hợp lệ | `Enrollment` | State machine/domain transition |
| Enrollment thuộc đúng inventory khóa học | Điểm điều phối và/hoặc inventory | `courseId` được kiểm khi reserve/release |
| Xác nhận ghi danh và giữ chỗ phải cùng thành công | Aggregate/transaction/workflow | Ranh giới lưu trữ và cơ chế lỗi |
| Ghi nhận thanh toán đã xác thực trước khi xác nhận | Application service + payment integration | Nguồn xác thực, idempotency và transaction |
| API báo trạng thái ghi danh | Read model/DTO | Contract hiển thị và quyền đọc |

Một dấu hiệu Inappropriate Intimacy là **A giữ bất biến riêng của B bằng cách sửa state của B**, thay vì để B bảo vệ thông qua thao tác có nghĩa.

Tuy nhiên, bất biến xuyên hai đối tượng không tự biến mất khi ta bọc field bằng method. Nếu yêu cầu **hai bản ghi lưu trữ phải nhất quán**, vấn đề còn liên quan transaction, locking, event hoặc cơ chế bù trừ. **Encapsulate Field không thay thế atomicity.**

## 7. Phương án refactoring: mỗi lớp sở hữu trạng thái của chính mình

Một bước hữu ích là **giữ hai lớp** nhưng thay các thao tác chạm nội bộ bằng API nghiệp vụ rõ ràng.

### 7.1. Inventory sở hữu phép giữ/trả chỗ

```ts
type EnrollmentRef = Readonly<{
  id: string;
  courseId: string;
}>;

type InventorySnapshot = Readonly<{
  courseId: string;
  remainingSeats: number;
  reservedCount: number;
}>;

class SeatInventory {
  private readonly reservedIds = new Set<string>();

  constructor(
    readonly courseId: string,
    private remaining: number
  ) {
    if (!Number.isSafeInteger(remaining) || remaining < 0) {
      throw new Error("INVALID_INVENTORY");
    }
  }

  reserve(ref: EnrollmentRef): void {
    if (ref.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (this.reservedIds.has(ref.id)) {
      throw new Error("ALREADY_RESERVED");
    }
    if (this.remaining <= 0) {
      throw new Error("NO_AVAILABLE_SEATS");
    }

    this.reservedIds.add(ref.id);
    this.remaining -= 1;
  }

  release(ref: EnrollmentRef): void {
    if (ref.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (!this.reservedIds.has(ref.id)) {
      throw new Error("RESERVATION_NOT_FOUND");
    }

    this.reservedIds.delete(ref.id);
    this.remaining += 1;
  }

  snapshot(): InventorySnapshot {
    return {
      courseId: this.courseId,
      remainingSeats: this.remaining,
      reservedCount: this.reservedIds.size
    };
  }
}
```

Đoạn code minh họa API cho một inventory **trong bộ nhớ**. Nó chưa kiểm soát tổng sức chứa khi khôi phục dữ liệu lịch sử, chưa quản lý nhiều instance, không có optimistic locking và không xử lý việc lưu xuống DB. Những phần ấy phải được thiết kế theo ngữ cảnh thật.

Điều được cải thiện:

- Caller không biết inventory sử dụng `Set`, `Map` hay bảng reservation.
- `reserve` kiểm **courseId, số chỗ và trùng ID** trong cùng một operation.
- `release` kiểm ID có tồn tại trước khi tăng số chỗ.
- `snapshot` chỉ công bố số liệu đọc; không trả về tham chiếu tới `reservedIds` để caller sửa.

Thay `Set` bằng cấu trúc khác **không nhất thiết buộc Enrollment sửa** nếu hợp đồng `reserve/release` giữ nguyên.

### 7.2. Enrollment sở hữu chuyển trạng thái

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  private status: EnrollmentStatus = "PENDING";

  constructor(
    readonly id: string,
    readonly courseId: string
  ) {}

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CONFIRMED";
  }

  cancel(): void {
    if (this.status !== "CONFIRMED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CANCELLED";
  }
}
```

Ở đây `Enrollment` không biết `SeatInventory` giữ chỗ bằng dữ liệu gì; `SeatInventory` không tự sửa `Enrollment.status`.

**Giới hạn của ví dụ:** `Enrollment.confirm()` nếu được gọi tùy ý vẫn có thể tạo trạng thái `CONFIRMED` khi chưa có chỗ. Vì vậy, không thể coi hai class đơn lẻ này đã bảo vệ **toàn bộ bất biến xuyên đối tượng**. Tầng điều phối và quyền sử dụng method phải được thiết kế để mọi đường hợp lệ đi qua quy trình nhất quán. Trong ngôn ngữ/hệ thống hỗ trợ aggregate boundary mạnh hơn, có thể chọn API aggregate thống nhất thay vì để method tự do.

## 8. Điều phối ở một nơi có trách nhiệm rõ ràng

Một **EnrollmentSeatCoordinator** có thể điều phối hai đối tượng ở mức **hợp đồng công khai**, không chạm private field.

```ts
class EnrollmentSeatCoordinator {
  confirm(
    enrollment: Enrollment,
    inventory: SeatInventory
  ): void {
    if (enrollment.courseId !== inventory.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.getStatus() !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    inventory.reserve({
      id: enrollment.id,
      courseId: enrollment.courseId
    });
    enrollment.confirm();
  }

  cancel(
    enrollment: Enrollment,
    inventory: SeatInventory
  ): void {
    if (enrollment.courseId !== inventory.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.getStatus() !== "CONFIRMED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    inventory.release({
      id: enrollment.id,
      courseId: enrollment.courseId
    });
    enrollment.cancel();
  }
}
```

Trong mô hình **đơn luồng, đồng bộ, trong bộ nhớ**, mã này minh họa ranh giới trách nhiệm: một nơi quyết định quy trình và hai object bảo vệ phần state của mình.

**Không được suy ra mã trên bảo đảm atomicity trong production.** Nếu một thao tác liên quan DB hoặc network, hai bước có thể không cùng commit; nếu nhiều request cạnh tranh cho chỗ cuối cùng, cần kiểm tra và cập nhật dưới **transaction/locking/constraint** thích hợp.

### Sơ đồ sau khi tách trách nhiệm

```mermaid
flowchart TD
    APP["Application/EnrollmentSeatCoordinator"] -->|"confirm(), cancel()"| ENR["Enrollment: trạng thái"]
    APP -->|"reserve(), release()"| INV["SeatInventory: reservation + sức chứa"]
    ENR --> ES["Enrollment status snapshot"]
    INV --> IS["Inventory snapshot"]
    APP --> TX["Transaction boundary khi lưu trữ"]
```

Hai lớp **không cần biết cách lưu trạng thái của nhau**. Vẫn còn coupling nghiệp vụ ở coordinator vì hai hành động phải phối hợp; đó là **coupling có chủ đích tại nơi có quyền điều phối**, không phải Inappropriate Intimacy giữa các đối tượng.

### Coordinator có thành God Class không?

Có thể, nếu nó dần chứa mọi quy tắc thanh toán, email, báo cáo, giá học phí, phân quyền, lịch học và persistence. Vì vậy, coordinator nên:

- Điều phối đúng **use case** giữ/trả chỗ.
- Dùng operation có tên của từng domain object.
- Không truy cập chi tiết DB/SDK khi có port phù hợp.
- Không sao chép quy tắc nội bộ của `SeatInventory`.
- Không được dùng như một “manager” tràn lan cho mọi chức năng.

Một lớp điều phối nhỏ không phải bất cập; **lớp điều phối biết mọi thứ** mới đáng xem lại.

## 9. Tính nguyên tử và cạnh tranh: điều mà Move Method không tự giải quyết

Giả sử còn **một chỗ** và hai request xác nhận hai ghi danh khác nhau đồng thời.

Nếu mỗi request tải một bản `SeatInventory` với `remaining = 1`, cả hai đều có thể gọi `reserve` trên bản riêng và ghi thành công nếu không có cơ chế điều kiện khi cập nhật DB. Kết quả **overbooking** có thể xảy ra dù code đã đóng gói tốt.

Ngoài ra, nếu DB đã lưu reservation nhưng việc lưu trạng thái Enrollment bị lỗi, dữ liệu có thể **lệch**. Một cách thiết kế cần xét là:

1. Bắt đầu transaction với phạm vi phù hợp.
2. Tải/khóa hoặc cập nhật inventory bằng điều kiện **còn chỗ**.
3. Kiểm ghi danh đúng khóa học và trạng thái hợp lệ.
4. Ghi reservation và trạng thái xác nhận **cùng một transaction** nếu chúng chung một hệ quản trị giao dịch.
5. Commit khi cả hai cập nhật hợp lệ; rollback khi lỗi.
6. Dùng unique constraint/idempotency key và xử lý retry theo contract.

### Pseudocode ở tầng lưu trữ

```ts
// Pseudocode thiết kế: không phải API có sẵn.
async function confirmEnrollmentInTransaction(
  enrollmentId: string
): Promise<void> {
  await unitOfWork.transaction(async tx => {
    const enrollment = await tx.enrollments.loadForUpdate(
      enrollmentId
    );
    const inventory = await tx.inventories.loadForUpdate(
      enrollment.courseId
    );

    coordinator.confirm(enrollment, inventory);

    await tx.inventories.save(inventory);
    await tx.enrollments.save(enrollment);
  });
}
```

Cần kiểm tra **thứ tự khóa, isolation level, optimistic/pessimistic locking, unique constraint, retry và giới hạn transaction** theo hệ lưu trữ thực tế. Nếu hai domain object thuộc **hai dịch vụ/database độc lập**, một transaction cục bộ có thể không bao trùm cả hai; có thể cần saga, outbox, idempotency và bù trừ được thiết kế rõ.

**Cải thiện ranh giới class không thay thế thiết kế nhất quán dữ liệu.** Đây là giới hạn quan trọng của bất cứ bài refactoring Inappropriate Intimacy nào có liên quan state được lưu.

## 10. Cách xử lý một ranh giới thực sự chung: aggregate hay coordinator?

Không có một phương án bắt buộc. Hãy chọn theo **quyền sở hữu dữ liệu, consistency boundary và lifecycle**.

| Bối cảnh | Phương án cân nhắc | Đánh đổi |
| --- | --- | --- |
| Enrollment và reservation luôn là một khối nghiệp vụ nhỏ, cùng transaction và cùng lifecycle | Gộp state hoặc dùng **aggregate** bảo vệ một hành động thống nhất | Aggregate có thể phình to; cần xem sức chứa có chia cho nhiều enrollment không |
| Inventory quản lý tài nguyên dùng chung cho nhiều enrollment | Giữ **SeatInventory** riêng và một coordinator/application service | Cần bảo đảm tính nhất quán liên đối tượng |
| Hai hệ thống độc lập quản lý trạng thái ghi danh và suất học | Port/hợp đồng, event/saga và bù trừ có kiểm soát | Tính nhất quán cuối cùng và xử lý lỗi phức tạp hơn |
| Hai lớp chỉ tách nhau bởi lịch sử tên gọi, thực tế cùng một vòng đời và cùng một chủ sở hữu | Cân nhắc **Merge Classes** | Có thể giảm indirection nhưng tăng kích thước class |
| Một policy chỉ dùng vài giá trị từ cả hai lớp, không sở hữu state | **Pure domain policy** nhận input hẹp | Không tự giải quyết update/transaction |
| Chỉ có một method liên tục hỏi field của lớp kia | **Move Method** hoặc **Hide Delegate** khi đúng trách nhiệm | Có thể tạo phụ thuộc ngược nếu di chuyển sai |

### Khi không nên gộp Enrollment và SeatInventory

Một inventory của khóa học phục vụ **nhiều ghi danh**, có thể được điều chỉnh bởi quản trị viên, đồng bộ với lịch lớp và kiểm soát số chỗ của cả khóa học. Nếu gộp inventory vào **mỗi** Enrollment, sẽ có nhiều bản dữ liệu sức chứa và rủi ro race/lệch state.

Ngược lại, nếu một “lớp phụ” chỉ giữ một nhóm trường của **chính một Enrollment**, được tạo/hủy cùng nó và không có người dùng độc lập, việc đưa nó về một aggregate duy nhất có thể hợp lý.

**Câu hỏi quyết định:** hai lớp đang đại diện cho **hai trách nhiệm nghiệp vụ có thật**, hay hai nửa của cùng một responsibility bị tách tùy tiện?

## 11. Những kỹ thuật refactoring có thể áp dụng

| Dấu hiệu đã xác minh | Kỹ thuật cân nhắc | Cần tránh |
| --- | --- | --- |
| Lớp A trực tiếp sửa nhiều field của B để thực hiện một nghiệp vụ | **Encapsulate Field** + operation có nghĩa trong B | Chỉ thêm `setX()`, `setY()` mà không bảo vệ bất biến |
| Một method ngoài lớp đọc sâu dữ liệu B để quyết định chủ yếu về B | **Move Method** tới B nếu B thực sự sở hữu quy tắc | Chuyển cả I/O hoặc dữ liệu của A vào B một cách máy móc |
| A phải đi qua chuỗi `B.getC().getD().getState()` | **Hide Delegate** hoặc API mục đích rõ | Tạo wrapper chuyển tiếp vô nghĩa cho mọi getter |
| Hai lớp cùng giữ nhóm dữ liệu có cùng lifetime | **Move Field / Extract Class / Merge Classes** theo ownership | Gộp chỉ vì co-change cao |
| A và B cùng kiểm các điều kiện giống nhau | **Extract Function/Domain Policy** nếu cùng một quy tắc | Gom các chính sách chỉ giống cú pháp nhưng khác ngữ nghĩa |
| Hai entity phải thay đổi nhất quán | **Application Service/Coordinator + transaction** | Coi việc thêm coordinator là đủ bảo đảm atomicity |
| Hai lớp tham chiếu hai chiều qua module import | **Dependency inversion/port** khi có ranh giới thật | Tạo quá nhiều interface “cho linh hoạt” |
| Một class đang dùng fields của lớp khác chỉ để định dạng output | **Mapper/Presenter** | Đưa format UI vào domain entity để xóa mọi dependency |

Đây là **các lựa chọn theo nguyên nhân**, không phải checklist bắt buộc thực hiện hết trong một lần refactoring.

## 12. Không để getter/setter che đi sự phụ thuộc nội bộ

Xem hai phiên bản:

```ts
// Phiên bản 1: sửa field trực tiếp.
inventory.remainingSeats -= 1;
inventory.reservedEnrollmentIds.add(enrollment.id);
```

```ts
// Phiên bản 2: bọc bằng setter, nhưng vẫn lộ quy trình.
inventory.setRemainingSeats(
  inventory.getRemainingSeats() - 1
);
inventory.getReservedEnrollmentIds().add(enrollment.id);
```

Phiên bản 2 **không giải quyết** vấn đề. Caller vẫn biết có hai field, thứ tự cập nhật, điều kiện số lượng và cấu trúc Set.

API phù hợp hơn có thể là:

```ts
inventory.reserve({
  id: enrollment.id,
  courseId: enrollment.courseId
});
```

Đây là thao tác có nghĩa về nghiệp vụ. Bản thân nó có thể được sửa nội bộ mà không buộc caller biết cách lưu reservation.

Tương tự, API trả `getReservedEnrollmentIds(): Set<string>` có thể vô tình để caller sửa state trực tiếp. Nếu cần cho phần đọc, hãy trả **snapshot read-only phù hợp** hoặc một kết quả truy vấn hẹp hơn, tránh lộ tham chiếu mutable.

**Độ thân mật bất hợp lý thường được duy trì bởi việc công khai quá nhiều chi tiết**, không nhất thiết bởi từ khóa `public`.

## 13. Một dạng khác: Message Chains và đọc sâu cấu trúc đối tượng

Không phải lúc nào Inappropriate Intimacy cũng có hai lớp sửa trực tiếp nhau. Có thể một lớp liên tục lần theo chuỗi đối tượng:

```ts
const timezone =
  enrollment.getCourse()
    .getSchedule()
    .getLocation()
    .getTimezone();
```

Nếu `EnrollmentFormatter` phải biết đường đi `Course → Schedule → Location → Timezone`, mọi lần đổi cấu trúc lưu lịch học có thể khiến formatter sửa. Đây là tín hiệu liên quan **Message Chains** và **Feature Envy**.

Có thể cân nhắc:

```ts
const timezone = courseSchedule.getTimezoneFor(
  enrollment.courseId
);
```

hoặc tạo một **projection** hẹp:

```ts
type EnrollmentDisplayData = Readonly<{
  courseTitle: string;
  timezone: string;
  startsAtUtcMs: number;
}>;
```

Điều quan trọng không phải luôn thêm `getTimezone()` vào mọi lớp trên chuỗi; một **query/presenter hợp đồng rõ** có thể tốt hơn khi nhu cầu chỉ thuộc giao diện.

Ngược lại, truy cập một DTO lồng nhau theo schema ổn định ở tầng adapter có thể hoàn toàn hợp lệ. Khi chuyển đổi payload từ đối tác, adapter **cần hiểu cấu trúc payload**; điều đó khác với domain entity phụ thuộc vào private state của entity khác.

## 14. Hai lớp thay đổi cùng nhau có khi nào hoàn toàn hợp lý?

Có. Hãy phân loại trước khi kết luận smell.

### 14.1. Client và adapter cùng thực hiện một hợp đồng được version hóa

`PaymentGatewayPort` và `VendorPaymentAdapter` có thể cùng thay đổi khi **hợp đồng thanh toán của chính hệ thống thay đổi**. Đó là thay đổi có chủ đích. Smell chỉ rõ hơn nếu domain phải biết lỗi nội bộ, tên field SDK hoặc quy tắc retry đặc thù của vendor.

### 14.2. Schema và mapper phải tương thích

Một DTO và mapper thường thay đổi cùng nhau khi **schema đổi**. Đây là một dependency có chủ đích. Cần bảo vệ bằng contract test và cơ chế version, chứ không tự động gộp DTO vào mapper.

### 14.3. Aggregate và repository

Khi domain entity có thêm field được lưu, repository mapping có thể phải cập nhật. Đó là mối quan hệ hợp đồng lưu trữ hợp lý. Nó đáng điều tra nếu entity trực tiếp ra SQL hoặc repository phải tự tái hiện quy tắc nghiệp vụ phức tạp vốn thuộc entity.

### 14.4. Hai implementation của một hợp đồng chung

Một interface và một implementation có thể cùng đổi khi năng lực mới được xác nhận. Không suy ra “thiết kế không tốt” chỉ vì commit chạm cả hai; cần xem **ý nghĩa thay đổi**.

### 14.5. Hợp tác domain có lý do

Enrollment và SeatInventory có quan hệ thật: một xác nhận có thể phải giữ chỗ. Chúng **phải phối hợp**, nhưng không nhất thiết cần đọc và sửa **chi tiết nội bộ** của nhau.

**Ranh giới tốt không loại bỏ mọi phụ thuộc; nó làm phụ thuộc có ý nghĩa, kiểm chứng được và ít lan truyền hơn.**

## 15. Phân biệt với những code smell liên quan

| Smell | Trọng tâm | Liên hệ với cặp lớp quá thân |
| --- | --- | --- |
| **Inappropriate Intimacy** | Hai thành phần biết quá nhiều chi tiết nội bộ của nhau | Mỗi thay đổi implementation kéo theo sửa phía kia |
| **Feature Envy** | Một method quan tâm dữ liệu/hành vi của đối tượng khác hơn của mình | Có thể là biểu hiện **một chiều** của sự thân mật |
| **Shotgun Surgery** | Một thay đổi nhỏ phải chỉnh nhiều nơi | Cặp lớp quá thân có thể là nguyên nhân, nhưng không phải nguyên nhân duy nhất |
| **Duplicate Code** | Logic giống nhau hoặc cùng quy tắc bị sao chép | Hai lớp có thể lặp kiểm tra cùng bất biến |
| **Large Class** | Quá nhiều trách nhiệm trong một lớp | Gộp cặp lớp bừa bãi có thể tạo Large Class |
| **Data Class** | Lớp giữ dữ liệu nhưng thiếu bảo vệ bất biến phù hợp | Caller tự sửa public fields làm tăng intimacy |
| **Message Chains** | Caller phải lần qua nhiều đối tượng | Thường làm lộ cấu trúc bên trong của một lớp |
| **Divergent Change** | Một lớp thay đổi vì nhiều lý do không liên quan | Có thể cần tách trách nhiệm trước khi Move Method |
| **Circular Dependency** | Các module phụ thuộc vòng | Có thể là biểu hiện kỹ thuật; đôi khi chỉ là import type, không đồng nghĩa sai domain |

**Đừng đặt tên smell rồi mặc định một kỹ thuật.** Cần giải thích cơ chế gây rủi ro: quyền thay đổi bị rò, bất biến bị phân tán, co-change do nội bộ hay vòng đời không rõ.

## 16. Kiểm thử trước khi refactoring cặp lớp

Trước khi chuyển trách nhiệm, hãy tạo test dựa trên **hành vi được cam kết**, không chỉ snapshot private field.

### 16.1. Ma trận hành vi minh họa

| Trạng thái Enrollment | Inventory | Operation | Kỳ vọng |
| --- | --- | --- | --- |
| PENDING | Còn một chỗ | Confirm | CONFIRMED, còn 0 chỗ, có 1 reservation |
| PENDING | Hết chỗ | Confirm | Lỗi `NO_AVAILABLE_SEATS`, không đổi state |
| CONFIRMED | Đã giữ ID | Confirm lại | Lỗi hoặc idempotent theo hợp đồng, không giữ thêm |
| CONFIRMED | Đã giữ ID | Cancel | CANCELLED, trả lại chỗ, bỏ reservation |
| CANCELLED | Đã trả chỗ | Cancel lại | Không tăng số chỗ lần thứ hai |
| PENDING | Inventory của khóa học khác | Confirm | Lỗi `COURSE_MISMATCH`, không đổi |
| CONFIRMED | Reservation bị thiếu bất thường | Cancel | Báo lỗi hợp đồng; không tăng sai số chỗ |

Ví dụ chọn **báo lỗi** ở một số thao tác lặp. Nếu hệ thống yêu cầu **idempotency**, test phải xác nhận hành vi thay thế thay vì coi báo lỗi là quy tắc phổ quát.

### 16.2. Unit test cho phối hợp

```ts
// Pseudocode theo phong cách Jest/Vitest.
test("confirm giữ một chỗ đúng khóa học", () => {
  const enrollment = new Enrollment("ENR-1", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 1);
  const coordinator = new EnrollmentSeatCoordinator();

  coordinator.confirm(enrollment, inventory);

  expect(enrollment.getStatus()).toBe("CONFIRMED");
  expect(inventory.snapshot()).toEqual({
    courseId: "COURSE-1",
    remainingSeats: 0,
    reservedCount: 1
  });
});

test("không còn chỗ thì không xác nhận", () => {
  const enrollment = new Enrollment("ENR-2", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 0);
  const coordinator = new EnrollmentSeatCoordinator();

  expect(() => coordinator.confirm(enrollment, inventory))
    .toThrow("NO_AVAILABLE_SEATS");

  expect(enrollment.getStatus()).toBe("PENDING");
  expect(inventory.snapshot().remainingSeats).toBe(0);
});
```

### 16.3. Test hủy và chống tăng chỗ hai lần

```ts
test("cancel chỉ trả lại chỗ một lần", () => {
  const enrollment = new Enrollment("ENR-3", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 1);
  const coordinator = new EnrollmentSeatCoordinator();

  coordinator.confirm(enrollment, inventory);
  coordinator.cancel(enrollment, inventory);

  expect(enrollment.getStatus()).toBe("CANCELLED");
  expect(inventory.snapshot().remainingSeats).toBe(1);
  expect(inventory.snapshot().reservedCount).toBe(0);

  expect(() => coordinator.cancel(enrollment, inventory))
    .toThrow("INVALID_ENROLLMENT_STATE");
  expect(inventory.snapshot().remainingSeats).toBe(1);
});
```

### 16.4. Test tích hợp về transaction và đồng thời

Các unit test ở trên **không** chứng minh cập nhật trong DB an toàn khi nhiều request cùng xác nhận chỗ cuối. Cần test tích hợp với cơ chế transaction thật:

- Hai request cùng tranh một chỗ, chỉ **một** có thể hoàn tất theo hợp đồng.
- Ghi inventory thành công nhưng ghi enrollment thất bại thì **không để lại dữ liệu dở** nếu giao dịch phải atomic.
- Retry sau timeout không giữ hai chỗ cho cùng ghi danh.
- Unique constraint về reservation không bị vượt qua.
- Hai khóa học khác nhau không bị sử dụng lẫn inventory.
- Đọc trạng thái sau khi commit phản ánh kết quả nhất quán.

Đừng dùng một fake trong bộ nhớ để kết luận về race condition của database. **Test đúng tầng sở hữu bất biến**.

## 17. Refactoring từng bước để tránh thay đổi hành vi ngoài ý định

Một lộ trình nhỏ, dễ review:

1. **Chốt hợp đồng đang hỗ trợ.** Viết bảng trạng thái và các đường xác nhận/hủy, phân biệt bug hiện tại với hành vi mong muốn.
2. **Tìm tất cả nơi đọc/ghi field.** Kể cả controller, job, persistence mapper, test helper và consumer ngoài module nếu có.
3. **Ghi bất biến và owner.** Inventory sở hữu reservation/capacity; Enrollment sở hữu trạng thái; workflow sở hữu sự phối hợp.
4. **Thêm characterization/contract tests.** Bắt cả đường thành công, lỗi, lặp và data inconsistency quan trọng.
5. **Thêm API hành vi có nghĩa.** Ví dụ `reserve` và `release` ở inventory, chưa vội xóa các caller cũ.
6. **Chuyển caller sang API mới theo phạm vi nhỏ.** Dùng adapter/delegation tạm thời nếu cần tương thích.
7. **Tập trung điều phối nghiệp vụ.** Đảm bảo mọi use case đều đi qua ranh giới nhất quán; không để đường ghi trực tiếp khác tồn tại.
8. **Đóng field/loại bỏ setter chung.** Chỉ sau khi caller đã chuyển và hợp đồng được xác minh.
9. **Kiểm persistence, transaction và rollback.** Refactoring object không tự bảo đảm tính nhất quán của dữ liệu lưu.
10. **Chạy test/diff/đánh giá lại coupling.** Có ít nơi cần sửa hơn khi đổi nội bộ một lớp không? Có tạo God Class mới không?

Nếu đang có **public API được client ngoài repo sử dụng**, việc bỏ setter hoặc đổi signature là **breaking change**. Cần quy trình tương thích/deprecation phù hợp, không chỉ thay toàn bộ code nội bộ rồi kết luận an toàn.

### Phân biệt refactoring và sửa bug

Nếu phiên bản cũ cho phép ghi danh `CONFIRMED` mà không giữ chỗ, chuyển sang bắt buộc giữ chỗ là một **thay đổi hành vi** dù đúng về nghiệp vụ. Nên xác nhận quy tắc, viết test kỳ vọng và báo rõ trong PR. Đừng tuyên bố “refactoring không đổi hành vi” khi đang sửa một lỗi trạng thái có thể quan sát.

## 18. Chỉ số và tín hiệu để đánh giá cải thiện

Không có ngưỡng tuyệt đối chứng minh hai lớp quá thân, nhưng có thể dùng các tín hiệu:

| Tín hiệu | Cách xem | Cảnh báo |
| --- | --- | --- |
| **Số chỗ đọc/ghi state của lớp kia** | Đếm các đường chạm field/collection và mức sâu | Một adapter hợp lệ có thể cần đọc nhiều field |
| **Phụ thuộc hai chiều** | Đồ thị import/call và ownership | Type-only import hoặc mapping không tự là lỗi |
| **Co-change có ý nghĩa** | Đọc commit liên quan thay đổi thật, loại format/migration | Tương quan không chứng minh nguyên nhân |
| **Số bất biến bị lặp** | Cùng điều kiện kiểm status, capacity ở bao nhiêu nơi | Có thể có kiểm tra ở nhiều biên do yêu cầu an toàn |
| **Số setter công khai trên state quan trọng** | Đánh giá khả năng vượt qua guard | ORM hoặc serialization có thể cần API đặc biệt |
| **Thời gian review và hiểu luồng** | Có phải mở cả hai class để hiểu một operation? | Phụ thuộc mức độ quen thuộc với domain |
| **Test setup coupling** | Test A cần xây đủ nội bộ B? | Test tích hợp hợp lý vẫn cần nhiều đối tượng |
| **Số bug thiếu đồng bộ** | Lỗi do chỉ sửa một nơi, cập nhật dở hoặc race | Phải xác nhận nguyên nhân gốc, không suy đoán |
| **Phạm vi thay đổi sau refactor** | Đổi nội bộ inventory có cần sửa enrollment không? | Thay đổi hợp đồng chung vẫn có thể cần sửa cả hai |

Mục tiêu không phải “ít import hơn” bằng mọi giá. Mục tiêu là **giảm phụ thuộc vào chi tiết thay đổi thường xuyên**, đưa bất biến về đúng chủ sở hữu và làm hợp đồng rõ ràng hơn.

## 19. Những cách “chữa” quá tay cần tránh

### 19.1. Gộp hai lớp chỉ vì co-change cao

Nếu SeatInventory là tài nguyên chung cho hàng trăm Enrollment, gộp vào một Enrollment có thể tạo **sức chứa bị sao chép**. Cần phân tích aggregate boundary, không chạy theo số commit.

### 19.2. Dời toàn bộ method sang lớp còn lại

Một class ban đầu chỉ có data có thể biến thành **Large Class** sở hữu cả pricing, persistence, notification, seat management và report. Move Method chỉ phù hợp khi method **thật sự thuộc** đối tượng nhận.

### 19.3. Bọc mọi field bằng getter/setter

Nếu caller vẫn biết khi nào phải gọi `setRemaining`, `addReservation` và `setConfirmed`, ranh giới hành vi vẫn bị lộ. Ưu tiên một operation nghiệp vụ có hợp đồng rõ và điều phối nhất quán.

### 19.4. Tạo một “Manager” biết hết nội bộ hai lớp

Một `EnrollmentInventoryManager` đọc mọi field private thông qua hàng loạt getter và tự ra quyết định vẫn chỉ **di chuyển Inappropriate Intimacy** sang lớp thứ ba. Coordinator đúng nghĩa **gọi hành vi có nghĩa**, không sở hữu lại logic nội bộ của mọi đối tượng.

### 19.5. Dùng interface cho mọi lời gọi một cách máy móc

DIP/port hữu ích khi có ranh giới cần cách ly, chẳng hạn repository hoặc dịch vụ ngoài. Tạo `IEnrollmentStatusGetter`, `IInventorySetWrapper` và nhiều factory chỉ để bọc dữ liệu không làm thiết kế tự động tốt hơn. Đây có thể là **Premature Generalization**.

### 19.6. Tin rằng unit test đủ bảo vệ concurrency

Unit test với hai object trong bộ nhớ không thay thế transaction và unique constraint trong DB. Sửa coupling có thể cần cả quyết định kiến trúc về **consistency**, nhưng đừng âm thầm triển khai thay đổi lưu trữ lớn khi nhiệm vụ ban đầu chỉ xử lý refactoring.

### 19.7. Xóa kiểm tra ở một tầng vì “đã kiểm ở nơi khác”

Có trường hợp kiểm tra trùng nhau nhưng phục vụ **hai biên tin cậy khác nhau**: validation ở API và bất biến trong domain. Đừng bỏ một guard cần thiết chỉ vì thấy cùng điều kiện được viết hai lần. Phải xác định nơi nào là **nguồn bảo đảm**, nơi nào kiểm input không tin cậy.

## 20. Quy trình chẩn đoán Inappropriate Intimacy trong code review

```mermaid
flowchart TD
    A["Nhìn thấy hai lớp liên tục đọc/ghi nội bộ nhau"] --> B["Lập bản đồ dependency và nơi thay đổi state"]
    B --> C["Đọc hợp đồng, owner, lifecycle và transaction"]
    C --> D{"Phụ thuộc vào chi tiết hay hành vi công khai?"}
    D -- "Hành vi có nghĩa" --> E["Kiểm tra coupling có chủ đích; có thể giữ"]
    D -- "Chi tiết nội bộ" --> F["Tìm bất biến và nguy cơ thay đổi đồng thời"]
    D -- "Chưa rõ" --> G["Xác minh caller, commit, test, dữ liệu và owner"]
    G --> C
    F --> H["Chọn owner + API có nghĩa + nơi điều phối"]
    H --> I["Khóa hành vi bằng test và kiểm transaction"]
    I --> J["Refactor nhỏ, giảm quyền truy cập trực tiếp"]
    J --> K["Đo lại co-change, trách nhiệm và khả năng bảo trì"]
```

Một checklist ngắn:

- [ ] Có bằng chứng A hiểu cấu trúc hoặc trạng thái riêng của B và **ngược lại** không?
- [ ] Những lời gọi giữa A/B đang dùng **hành vi công khai** hay điều khiển field/getter chain?
- [ ] Đã phân biệt **co-change do nghiệp vụ** với co-change do nội bộ/format?
- [ ] Có một bất biến nào bị kiểm hoặc sửa ở nhiều nơi không?
- [ ] Ownership của trạng thái và transaction đã được làm rõ chưa?
- [ ] Có caller/consumer ngoài module hoặc data mapping cần giữ tương thích không?
- [ ] Có test bảo vệ chuyển trạng thái, lỗi một phần, idempotency và concurrency khi liên quan không?
- [ ] Refactoring có làm giảm phụ thuộc chi tiết mà không tạo God Class hoặc abstraction thừa không?

### Mẫu quyết định trong pull request

```text
Cặp lớp: [...]
Dấu hiệu cụ thể:
  A đọc/ghi nội bộ B tại [...]
  B đọc/ghi nội bộ A tại [...]

Hợp đồng nghiệp vụ:
  [...]

Bất biến và owner:
  - A: [...]
  - B: [...]
  - Workflow/transaction: [...]

Bằng chứng co-change:
  [commit/change request có ý nghĩa; không tính format]

Phương án:
  [giữ collaboration / encapsulate / Move Method /
   policy / coordinator / merge có điều kiện]

Những gì không thay đổi:
  [API, lỗi, persistence, side effect, thứ tự nếu cần]

Test:
  [unit, characterization, integration, contract, concurrency]

Điều chưa xác minh:
  [...]
```

## 21. Bài tập thực hành: lịch lớp và điểm danh hiểu quá sâu về nhau

Một hệ thống có hai lớp sau:

```ts
class CourseSession {
  public startsAtUtcMs: number;
  public endsAtUtcMs: number;
  public attendanceClosed = false;

  constructor(
    public readonly id: string,
    startsAtUtcMs: number,
    endsAtUtcMs: number
  ) {
    this.startsAtUtcMs = startsAtUtcMs;
    this.endsAtUtcMs = endsAtUtcMs;
  }

  reschedule(
    tracker: AttendanceTracker,
    newStart: number,
    newEnd: number
  ): void {
    this.startsAtUtcMs = newStart;
    this.endsAtUtcMs = newEnd;

    // CourseSession biết chính xác tracker lưu cửa sổ ở đâu.
    tracker.windowStartUtcMs = newStart;
    tracker.windowEndUtcMs = newEnd;
  }
}

class AttendanceTracker {
  public windowStartUtcMs: number;
  public windowEndUtcMs: number;

  constructor(
    startUtcMs: number,
    endUtcMs: number
  ) {
    this.windowStartUtcMs = startUtcMs;
    this.windowEndUtcMs = endUtcMs;
  }

  canCheckIn(
    session: CourseSession,
    nowUtcMs: number
  ): boolean {
    // Tracker đọc sâu và phụ thuộc vào ba field của session.
    return !session.attendanceClosed
      && nowUtcMs >= session.startsAtUtcMs
      && nowUtcMs < session.endsAtUtcMs
      && nowUtcMs >= this.windowStartUtcMs
      && nowUtcMs < this.windowEndUtcMs;
  }
}
```

Đây là mã cố ý chứa vấn đề. Nó chưa có validation mốc thời gian, ownership, transaction hoặc chính sách khi lịch được đổi sau khi học viên đã điểm danh.

### Câu hỏi

1. **Chỉ ra đường phụ thuộc hai chiều.** CourseSession biết field nội bộ nào của AttendanceTracker? AttendanceTracker biết những field nào của CourseSession?
2. **Tìm các bất biến chưa rõ:** `startsAt < endsAt`, khung điểm danh, trạng thái đóng điểm danh và quyền thay lịch.
3. **Lập một tình huống co-change:** nếu cho phép mở điểm danh trước 10 phút, những nơi nào có thể phải sửa?
4. **Xác định owner:** cửa sổ điểm danh nên thuộc Session, AttendancePolicy hay một workflow riêng? Nêu bằng chứng cần xác minh.
5. **Đề xuất API có nghĩa** thay vì `tracker.windowStartUtcMs = ...` và getter chain.
6. **Nếu cửa sổ điểm danh luôn bằng lịch lớp**, tại sao lưu hai bản sao có thể gây lệch? Có thể chỉ tính từ một nguồn sự thật không?
7. **Nếu cửa sổ điểm danh có thể mở sớm/đóng muộn độc lập**, tại sao không nên tự loại bỏ AttendanceTracker?
8. **Thiết kế test:** trước giờ, đúng giờ bắt đầu, đúng giờ kết thúc, session đã đóng, reschedule và dữ liệu lịch sử.
9. **Nêu rủi ro transaction:** nếu lưu lịch lớp thành công nhưng cập nhật tracker thất bại, cần làm gì?
10. **Đưa ra quyết định có điều kiện:** khi nào nên Move Method, tạo policy hoặc coordinator, và khi nào giữ hai lớp độc lập?

### Gợi ý đối chiếu

- `CourseSession.reschedule` trực tiếp ghi **hai field trong AttendanceTracker**; `AttendanceTracker.canCheckIn` lại đọc **các field chi tiết của CourseSession**. Đây là tín hiệu phụ thuộc nội bộ hai chiều.
- Nếu cửa sổ điểm danh phải luôn trùng lịch lớp, việc lưu cả hai bộ timestamp có thể là **dữ liệu dư thừa**. Khi ấy, một policy đọc **một nguồn thời gian có thẩm quyền** có thể phù hợp hơn.
- Nếu cửa sổ điểm danh có quy tắc mở sớm/đóng muộn hoặc được quản trị độc lập, AttendanceTracker có lý do để sở hữu trạng thái riêng. Hãy làm rõ hợp đồng, không tự xóa lớp chỉ vì các timestamp giống nhau.
- Các test biên phải phân biệt `now == start`, `now == end`, session đóng và lịch thay đổi giữa hai lần đọc.
- Khi có DB hoặc event, cần xác định **transaction hoặc cơ chế cập nhật nhất quán**; việc chỉ đổi getter sang method không giải quyết lưu dở.
- Nếu logic `canCheckIn` chỉ cần một trạng thái và một khung giờ do CourseSession sở hữu, Move Method có thể hợp lý. Nếu điểm danh có chính sách phiên bản độc lập, một **AttendancePolicy** có input rõ có thể tốt hơn.
- Không nên kết luận bằng một rule “hai lớp cùng sửa thì merge”; hãy giải thích **lý do thay đổi, dữ liệu sở hữu và giới hạn nhất quán**.

## 22. Ghi nhớ

**Inappropriate Intimacy không có nghĩa hai lớp không được liên lạc với nhau.** Vấn đề là chúng **biết quá nhiều về cách đối phương tổ chức và thay đổi nội bộ**, đến mức ranh giới trách nhiệm không còn giúp che giấu sự phức tạp.

Dấu hiệu quan trọng cần nhận diện là **lớp đôi thường phải sửa đồng thời vì phụ thuộc vào chi tiết của nhau**, không chỉ vì cùng tham gia một yêu cầu nghiệp vụ.

Trước khi chọn refactoring, hãy hỏi:

1. **Thay nội bộ A nhưng giữ nguyên hợp đồng có buộc B sửa không?**
2. **A và B có tự đọc/ghi các field và bất biến đáng lẽ bên kia phải quản lý không?**
3. **Một bất biến xuyên hai đối tượng cần được bảo vệ ở ranh giới giao dịch nào?**
4. **Có test và bằng chứng co-change cho thấy đây là khó khăn bảo trì thật không?**
5. **Cách sửa có giữ được hai trách nhiệm riêng, hay đang đẩy mọi thứ vào một “manager”/God Class mới?**

Refactoring đúng thường là **giảm sự hiểu biết về nội bộ**, tạo API nghiệp vụ có nghĩa, đặt bất biến tại đúng chủ sở hữu và điều phối những hành động bắt buộc đi cùng nhau ở một nơi được kiểm soát. Mục tiêu là **thay đổi dễ dự đoán hơn, ít sai lệch hơn và có khả năng kiểm chứng**, chứ không phải ép số lượng class, method hoặc dependency về một con số tùy ý.
