# Phân tích nhóm trường và phương thức thường được sử dụng cùng nhau

## Mục tiêu bài học

Một lớp có nhiều trường (fields) và phương thức (methods) có thể là dấu hiệu **Large Class – Lớp quá lớn**. Nhưng số dòng, số trường hoặc số phương thức riêng lẻ chưa cho biết lớp đã ôm nhiều trách nhiệm hay chưa. Câu hỏi đáng giá hơn là: **những phương thức nào thường đọc và thay đổi cùng một nhóm trạng thái, và các nhóm đó có đại diện cho những trách nhiệm nghiệp vụ độc lập không?**

Trong chương **Lớp quá lớn**, ta học cách lập bản đồ quan hệ **trường – phương thức**, tìm các cụm có tính gắn kết (cohesion), rồi kiểm chứng xem chúng có phù hợp để tách thành đối tượng hoặc dịch vụ riêng hay không.

Bài học đặt trong phạm vi nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** để đánh giá trách nhiệm và khả năng bảo trì. Việc tách lớp chỉ nên được quyết định sau khi xem xét ngữ cảnh, test, lịch sử thay đổi và các chỉ số có ý nghĩa.

Sau bài học, bạn có thể:

- Phân biệt **trường thường được dùng chung** với **trường vô tình xuất hiện cùng nhau** do constructor, serializer hoặc method tiện ích.
- Dựng **ma trận truy cập trường – phương thức**, phân biệt đọc, ghi và lời gọi gián tiếp.
- Nhận diện các nhóm phương thức xoay quanh một tập trạng thái và bất biến nghiệp vụ.
- Dùng thêm caller, lịch sử thay đổi, test và chỉ số cohesion để xác nhận hoặc bác bỏ giả thuyết Large Class.
- Chọn ranh giới `Extract Class`, `Extract Function` hoặc giữ nguyên lớp, đồng thời bảo vệ hợp đồng khi refactoring.

## 1. Vì sao phân tích nhóm trường – phương thức?

Giả sử lớp `CourseEnrollment` vừa quản lý trạng thái ghi danh, vừa tính học phí, vừa soạn thông báo. Nếu chỉ đọc tên lớp và thấy nó có nhiều method, ta có thể vội đề xuất tách thành ba lớp. Nhưng điều này bỏ qua những câu hỏi quan trọng:

- Những trường nào được các phương thức **dùng chung để bảo vệ một bất biến**?
- Có trường nào được **nhiều nhóm** cùng dùng vì nó là dữ liệu nhận dạng hoặc trạng thái cốt lõi?
- Các phương thức có thật sự thay đổi vì **những lý do nghiệp vụ khác nhau** không?
- Có method chỉ **trình bày dữ liệu** hoặc ánh xạ DTO nên chạm đến nhiều trường mà không sở hữu quy tắc nào?
- Nếu chuyển một nhóm method sang lớp mới, phải chuyển cả trạng thái, tạo thêm liên kết hai chiều hoặc mở public setter không?

Đồ thị quan hệ trường – phương thức giúp chúng ta nhìn rõ **sự gắn kết bên trong lớp**. Tuy nhiên, đồ thị chỉ mô tả **ai sử dụng dữ liệu nào**, chưa tự kết luận **ai nên sở hữu dữ liệu đó**.

### Phân biệt vài khái niệm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cohesion (tính gắn kết)** | Các method và state có phục vụ cùng một trách nhiệm không? | Các method cập nhật `status` và `enrolledAt` theo cùng quy tắc ghi danh |
| **Coupling (mức phụ thuộc)** | Một nhóm có cần biết hoặc gọi các nhóm khác nhiều đến đâu? | Notification cần truy cập trực tiếp toàn bộ trạng thái thanh toán |
| **Invariant (bất biến)** | Những điều gì phải luôn đúng khi state thay đổi? | Chỉ ghi nhận thanh toán cho một đăng ký đủ điều kiện |
| **Reason to change (lý do thay đổi)** | Yêu cầu nào buộc sửa method hoặc field? | Chính sách giảm giá khác với nội dung email |
| **Ownership (quyền sở hữu trạng thái)** | Thành phần nào có thẩm quyền kiểm tra và cập nhật state? | Lifecycle ghi danh quản lý chuyển `DRAFT` sang `ENROLLED` |

**Một lớp lớn nhưng có một tập bất biến gắn chặt có thể vẫn là thiết kế hợp lý.** Ngược lại, một lớp nhỏ vẫn có thể trộn nhiều trách nhiệm nếu các nhóm state độc lập nhưng bị ghép lại không cần thiết.

## 2. Ví dụ: lớp chứa ba nhóm trách nhiệm

Xem một phiên bản TypeScript rút gọn. Mục đích là chỉ ra quan hệ giữa method và field; mã chưa bao gồm toàn bộ validation, lưu trữ, đồng thời hay tích hợp cần thiết cho hệ thống thực tế.

```ts
type EnrollmentStatus = "DRAFT" | "ENROLLED" | "CANCELLED";

class CourseEnrollment {
  constructor(
    readonly studentId: string,
    readonly courseId: string,
    private status: EnrollmentStatus,
    private enrolledAt: Date | null,
    private baseFeeVnd: number,
    private discountPercent: number,
    private paidAmountVnd: number | null,
    private recipientEmail: string,
    private noticeTemplate: string,
    private lastNoticeAt: Date | null
  ) {}

  confirm(now: Date): void {
    if (this.status !== "DRAFT") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "ENROLLED";
    this.enrolledAt = now;
  }

  cancel(): void {
    if (this.status !== "ENROLLED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CANCELLED";
  }

  calculatePayableVnd(): number {
    return Math.round(
      this.baseFeeVnd * (100 - this.discountPercent) / 100
    );
  }

  recordPayment(amountVnd: number): void {
    if (this.status !== "ENROLLED") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.paidAmountVnd = amountVnd;
  }

  buildNotice(): { to: string; subject: string } {
    return {
      to: this.recipientEmail,
      subject: this.noticeTemplate + ": " + this.status
    };
  }

  markNotified(now: Date): void {
    this.lastNoticeAt = now;
  }

  receiptSummary() {
    return {
      status: this.status,
      amountVnd: this.paidAmountVnd,
      recipientEmail: this.recipientEmail
    };
  }
}
```

Lớp có thể được chia thành **những mảng quan tâm sơ bộ**:

1. **Vòng đời ghi danh:** `status`, `enrolledAt`, `confirm()`, `cancel()`.
2. **Học phí và thanh toán:** `baseFeeVnd`, `discountPercent`, `paidAmountVnd`, `calculatePayableVnd()`, `recordPayment()`.
3. **Thông báo:** `recipientEmail`, `noticeTemplate`, `lastNoticeAt`, `buildNotice()`, `markNotified()`.

`recordPayment()` cũng đọc `status`; `buildNotice()` và `receiptSummary()` đọc dữ liệu nằm ngoài nhóm của mình. Đây là những **cạnh nối giữa các cụm**, cần tìm hiểu chứ không thể xóa bỏ chỉ bằng cách chuyển phương thức sang file khác.

## 3. Lập ma trận truy cập trường – phương thức

Hãy lập bảng **mỗi hàng là method**, **mỗi cột là field**. Ký hiệu:

- **R:** đọc giá trị, kể cả dùng trong điều kiện.
- **W:** ghi giá trị.
- **R/W:** vừa đọc vừa ghi.
- **–:** không truy cập trực tiếp trong thân method.

Bảng dưới đây chỉ xét các method nghiệp vụ trong ví dụ; constructor và thao tác serializer được tạm tách khỏi phép đo để tránh che mờ cấu trúc.

| Method | `status` | `enrolledAt` | `baseFeeVnd` | `discountPercent` | `paidAmountVnd` | `recipientEmail` | `noticeTemplate` | `lastNoticeAt` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `confirm` | R/W | W | – | – | – | – | – | – |
| `cancel` | R/W | – | – | – | – | – | – | – |
| `calculatePayableVnd` | – | – | R | R | – | – | – | – |
| `recordPayment` | R | – | – | – | W | – | – | – |
| `buildNotice` | R | – | – | – | – | R | R | – |
| `markNotified` | – | – | – | – | – | – | – | W |
| `receiptSummary` | R | – | – | – | R | R | – | – |

Từ ma trận, có thể rút ra **giả thuyết**:

- `confirm` và `cancel` cùng động đến `status`: có khả năng cùng trách nhiệm quản lý chuyển trạng thái.
- `calculatePayableVnd` dùng riêng hai field giá: một **nhóm tính toán tương đối độc lập**.
- `buildNotice` và `markNotified` thuộc cùng khái niệm “thông báo”, nhưng **không có field chung** trong bảng. Cần hiểu ngữ nghĩa và luồng gọi, không thể chỉ dựa vào giao của tập field.
- `status` nối nhiều method: đây có thể là **bất biến cốt lõi** mà các chức năng khác cần tham khảo; không mặc định coi nó là “trường dùng sai chỗ”.
- `receiptSummary` chạm ba nhóm: nhiều khả năng là **method chiếu dữ liệu cho báo cáo/DTO**. Nó không nhất thiết có quyền sở hữu toàn bộ các quy tắc này.

**Nhận diện cụm là bước sinh giả thuyết, không phải thuật toán tự động tách lớp.** Các field có tên khác nhau vẫn có thể cùng bảo vệ một bất biến; ngược lại, field dùng chung không đảm bảo các method có cùng trách nhiệm.

## 4. Hình dung dưới dạng đồ thị hai phía

Ma trận có thể đổi thành đồ thị với hai loại nút: **method** và **field**. Cạnh nghĩa là method đọc hoặc ghi field. Đồ thị bên dưới chỉ chọn các liên hệ chính để dễ nhìn:

```mermaid
flowchart LR
    subgraph M["Phương thức"]
      C["confirm"]
      X["cancel"]
      P["calculatePayableVnd"]
      RP["recordPayment"]
      N["buildNotice"]
      NN["markNotified"]
      S["receiptSummary"]
    end
    subgraph F["Trường"]
      ST["status"]
      EA["enrolledAt"]
      BF["baseFeeVnd"]
      DP["discountPercent"]
      PA["paidAmountVnd"]
      EM["recipientEmail"]
      NT["noticeTemplate"]
      LN["lastNoticeAt"]
    end
    C --- ST
    C --- EA
    X --- ST
    P --- BF
    P --- DP
    RP --- ST
    RP --- PA
    N --- ST
    N --- EM
    N --- NT
    NN --- LN
    S --- ST
    S --- PA
    S --- EM
```

Khi nhìn vào đồ thị, hãy tìm:

- **Vùng đậm đặc:** nhiều method cùng kết nối với một số field liên quan; có thể là một trách nhiệm cần giữ chung.
- **Vùng gần như tách biệt:** nhóm method đọc/ghi ít field của nhóm khác; có thể là ứng viên để trích xuất.
- **Field cầu nối:** field như `status` có thể được nhiều nhóm dùng vì là thông tin cốt lõi.
- **Method cầu nối:** method như `receiptSummary` có thể đọc dữ liệu từ nhiều nhóm để tổng hợp, nhưng không quyết định chính sách.

Có thể xây đồ thị và tìm cụm bằng công cụ phân tích tĩnh, nhưng vẫn phải **đối chiếu ý nghĩa nghiệp vụ, quyền sở hữu dữ liệu và phụ thuộc runtime**.

## 5. Đọc truy cập trực tiếp, gián tiếp và qua hệ thống bên ngoài

Trong mã thật, việc tìm `this.field` hoặc `fieldName` chỉ là bước đầu. Có những kết nối không xuất hiện trực tiếp:

```ts
class EnrollmentFacade {
  private status: EnrollmentStatus = "DRAFT";

  isActive(): boolean {
    return this.status === "ENROLLED";
  }

  buildNotice(): string {
    // Đọc status gián tiếp qua một method.
    return this.isActive() ? "Welcome" : "Not active";
  }
}
```

Nếu chỉ ghi rằng `buildNotice()` không dùng field nào, kết quả sai về **phụ thuộc dữ liệu gián tiếp**. Tuy nhiên, khi lập ma trận cần phân biệt **truy cập trực tiếp** và **truy cập qua lời gọi**: nếu tính mọi phụ thuộc bắc cầu như truy cập trực tiếp, một helper dùng chung có thể khiến gần như mọi method trông “gắn kết” giả tạo.

### Quy trình truy vết hợp lý

1. Đọc field và nơi khởi tạo, sau đó tìm **read references** và **write references** theo IDE hoặc tìm kiếm mã nguồn.
2. Với method gọi helper, ghi **cạnh lời gọi method → method**; chỉ gộp ảnh hưởng bắc cầu khi cần phân tích riêng.
3. Kiểm tra getter, setter, property accessor, kế thừa, composition và các delegate.
4. Đọc các điểm thay đổi trạng thái: transaction, cache, event handler, repository hoặc adapter ngoài lớp.
5. Xem constructor, mapper và serializer riêng, vì chúng có thể chạm gần như mọi field chỉ để nạp hoặc xuất dữ liệu.
6. Đối chiếu với test và luồng runtime, nhất là các trường hợp dynamic dispatch, reflection, dependency injection hoặc event.

Một truy cập gián tiếp vẫn có thể là phụ thuộc quan trọng. Nhưng **không nên cộng mọi loại truy cập vào một điểm cohesion duy nhất** nếu chúng có ý nghĩa khác nhau.

## 6. Đọc cụm dưới góc nhìn bất biến, thay vì chỉ dưới góc nhìn giống nhau

Một nhóm field dùng cùng nhau thường có ý nghĩa khi nó cùng bảo vệ **một bất biến nghiệp vụ**. Ví dụ:

| Nhóm dự kiến | Field chính | Quy tắc cần giữ | Câu hỏi mở |
| --- | --- | --- | --- |
| Vòng đời ghi danh | `status`, `enrolledAt` | Không chuyển trạng thái trái quy tắc; thời điểm được ghi nhất quán | Có thêm `SUSPENDED`, `EXPIRED` hoặc chuyển ngược không? |
| Tính học phí | `baseFeeVnd`, `discountPercent` | Số phải trả theo chính sách và đơn vị tiền đã xác nhận | Làm tròn thế nào, giá có thay đổi theo ngày hiệu lực không? |
| Ghi nhận thanh toán | `paidAmountVnd`, transaction ID nếu có | Không ghi hai lần cho cùng giao dịch; không báo đã thanh toán khi thực tế chưa được xác nhận | Trạng thái thanh toán do ai sở hữu? |
| Thông báo | `recipientEmail`, `noticeTemplate`, `lastNoticeAt` | Nội dung và thời điểm thông báo phù hợp hợp đồng | Có cần truy vết retry, template version, opt-in không? |

Ở ví dụ, `calculatePayableVnd()` và `recordPayment()` cùng gắn với **tiền**, nhưng một hàm làm **phép tính** còn hàm kia cập nhật **trạng thái thanh toán**. Hai trách nhiệm có thể cần tách khác nhau khi có gateway hoặc đối soát. Vì thế, **cùng miền dữ liệu không đồng nghĩa cùng lifecycle**.

Ngược lại, `confirm()` và `cancel()` sử dụng `status` và cùng bảo vệ phép chuyển trạng thái. Dù `cancel()` không đọc `enrolledAt`, ta vẫn có lý do nghiệp vụ để giữ nó gần phần vòng đời ghi danh.

### Câu hỏi kiểm tra quyền sở hữu

- Ai **có quyền quyết định** giá trị của field, và ai chỉ **tham khảo**?
- Khi một field thay đổi, method nào bắt buộc chạy cùng hoặc trong cùng transaction?
- Bất biến có thể bảo đảm trong một đối tượng độc lập không, hay phải phối hợp nhiều hệ thống?
- Đặt field vào lớp khác có khiến nơi cũ phải gọi chuỗi getter/setter mới để làm việc không?
- Một field liên kết hai nhóm vì **quy tắc thật sự chung** hay vì thiết kế hiện tại cho mọi thành phần truy cập trực tiếp?

Đây là các câu hỏi quyết định việc phân tách an toàn hơn nhiều so với “hai method có dùng chung field không”.

## 7. Kết hợp lịch sử thay đổi và bên gọi

Ma trận chỉ mô tả **ảnh chụp cấu trúc hiện tại**. Để hiểu trách nhiệm, cần thêm hai góc nhìn: **những phần thường đổi cùng nhau** và **ai sử dụng nhóm chức năng ấy**.

### 7.1. Nhóm thay đổi cùng nhau

Giả sử từ lịch sử commit và ticket đã xác nhận:

- Thay đổi chính sách học phí thường sửa `calculatePayableVnd()` và test bảng giá.
- Thay đổi trạng thái ghi danh thường sửa `confirm()`, `cancel()` và test transition.
- Thay đổi nội dung email thường sửa `buildNotice()` và template.
- Không có yêu cầu nghiệp vụ nào cần sửa cả ba nhóm đồng thời ngoài một lần di chuyển file lớn.

Đây là bằng chứng bổ sung rằng **các lý do thay đổi có thể độc lập**, phù hợp góc nhìn **Single Responsibility Principle (SRP)**.

Nhưng nếu mọi thay đổi chính sách giá bắt buộc đi cùng một thay đổi trạng thái nhất quán và cùng thuộc một chủ thể nghiệp vụ, tách các field ra hai đối tượng độc lập có thể **tăng chi phí phối hợp**.

### 7.2. Nhóm caller

| Caller giả định | Chức năng dùng | Thông tin cần |
| --- | --- | --- |
| Enrollment API | `confirm()`, `cancel()` | Trạng thái và quy tắc chuyển trạng thái |
| Pricing preview | `calculatePayableVnd()` | Giá dự kiến và chính sách hiện hành |
| Payment handler | `recordPayment()` | Kết quả giao dịch và điều kiện ghi nhận |
| Notification worker | `buildNotice()`, `markNotified()` | Email, template, lịch sử gửi |
| Reporting job | `receiptSummary()` | Snapshot dữ liệu đã xác nhận |

Đây là **callers giả định để minh họa**, không phải kết quả truy vết một repository thật. Trong dự án thực tế, phải xác minh từ call sites, message handlers, route, lịch trình job và các hệ thống tích hợp.

Nếu các nhóm caller thay đổi độc lập mà đều phải phụ thuộc vào một lớp khổng lồ, có thể còn câu hỏi về **Interface Segregation Principle (ISP)**: một client cần đọc giá liệu có phải biết toàn bộ các method thông báo và thanh toán không?

## 8. Những liên hệ dễ gây kết luận sai

### Constructor “dùng” mọi field

Constructor thiết lập tất cả giá trị ban đầu. Nếu đưa nó vào đồ thị như một method nghiệp vụ thông thường, **mọi field đều có chung một nút**, gây cảm giác tất cả đều gắn kết. Hãy phân tích constructor riêng: cách khởi tạo đầy đủ có thể cần thiết, nhưng nó không chứng minh mọi quy tắc nên ở chung một lớp.

### Serializer, mapper và hàm `toJSON()`

Một phương thức xuất dữ liệu đọc gần như mọi field vì nhiệm vụ của nó là **trình bày toàn bộ snapshot**. Nó có thể là method cầu nối mà không phải lý do để gộp chính sách thanh toán, ghi danh và thông báo vào một trách nhiệm.

### Getter và setter dùng chung

Nếu mọi method gọi `getStatus()` hoặc `setState()`, đồ thị truy cập gián tiếp có thể xuất hiện một “trung tâm” duy nhất. Tính gắn kết này có thể do accessor phổ biến tạo ra, chứ chưa phản ánh chung ý nghĩa nghiệp vụ.

### Field chỉ đọc, immutable hoặc dữ liệu nhận dạng

`studentId` và `courseId` có thể được rất nhiều method đọc nhưng gần như không đổi. Chúng có thể làm tất cả cụm có vẻ liên kết dù thực ra chỉ dùng để gắn định danh. Phân biệt **trường nhận dạng dùng chung** với **trạng thái được cập nhật để giữ bất biến**.

### Các method không dùng chung field nhưng cùng một quy tắc

`buildNotice()` và `markNotified()` có thể không chia sẻ trường nào nhưng cùng thuộc một quy trình thông báo. Chỉ dùng ma trận truy cập sẽ bỏ sót sự liên kết theo **mục đích và workflow**.

### Gọi nhiều method của đối tượng khác

Một method chủ yếu thao tác dữ liệu của một đối tượng khác có thể gợi ý **Feature Envy**, nhưng không thể kết luận nên chuyển method chỉ vì số lần truy cập thuộc tính. Cần xác định ai sở hữu quy tắc, và liệu việc chuyển method có kéo I/O hoặc chi tiết hạ tầng vào entity không.

## 9. Sử dụng chỉ số cohesion một cách thận trọng

Một số công cụ tính các biến thể của **LCOM (Lack of Cohesion of Methods)** hoặc **TCC/LCC (Tight/Loose Class Cohesion)** từ các quan hệ field–method.

| Chỉ số hoặc tín hiệu | Ý nghĩa hữu ích | Giới hạn |
| --- | --- | --- |
| Số method/field, độ dài lớp | Tìm ứng viên cần đọc kỹ | Không chỉ ra trách nhiệm hay ranh giới tách |
| Các biến thể **LCOM** | Ước lượng mức thiếu gắn kết dựa trên field dùng chung hoặc các thành phần liên thông | Nhiều công thức LCOM khác nhau; không so giá trị nếu không biết định nghĩa |
| **TCC/LCC** | Ước lượng tỷ lệ các cặp method có liên hệ trực tiếp/gián tiếp | Getter, constructor và helper chung có thể làm kết quả méo |
| Số nhóm trong đồ thị method–field | Gợi ý các cụm tách biệt | Nhóm tách biệt về dữ liệu có thể vẫn cùng bất biến nghiệp vụ |
| **Change coupling** | Các method/file có hay thay đổi cùng nhau | Một lần đổi tên hoặc reformat hàng loạt có thể tạo nhiễu |
| Mức độ truy cập state dùng chung | Cho thấy vị trí có nguy cơ phối hợp cao | Một field chung có thể hoàn toàn hợp lý |
| Fan-in/fan-out của method | Chỉ ra phạm vi ảnh hưởng và số phụ thuộc | Nhiều caller không nhất thiết là thiết kế kém |

Ví dụ đơn giản: nếu ba method `A`, `B`, `C` thì `A` và `B` đều đọc `price`, còn `C` chỉ ghi `lastEmailSentAt`, ta có hai nhóm không nối nhau qua field. Một phép đo cohesion có thể đánh dấu đây là đối tượng đáng xem xét. Nhưng nếu `C` là bước sau cùng của một workflow bảo vệ cùng trạng thái nghiệp vụ, **việc tách hoặc giữ** vẫn cần phân tích hành vi.

**Không dùng một ngưỡng LCOM hoặc số dòng như phán quyết tuyệt đối**. Hãy so sánh trong cùng ngôn ngữ, cùng cách tính, cùng quy ước và kết hợp với test, lịch sử thay đổi và quyền sở hữu nghiệp vụ.

## 10. Từ cụm quan sát được đến đề xuất thiết kế

Sau khi xác nhận các nhóm trách nhiệm, có thể hình dung một phương án cấu trúc:

```mermaid
flowchart TD
    USE["Use case / Application service"]
    USE --> LIFE["Enrollment lifecycle"]
    USE --> PRICE["Enrollment pricing policy"]
    USE --> PAY["Payment record / payment port"]
    USE --> NOTICE["Notification composition / delivery port"]
    LIFE --> READ["Enrollment snapshot"]
    PRICE --> READ
    NOTICE --> READ
```

Đây chỉ là **sơ đồ lựa chọn**, không phải khẳng định hệ thống phải có đúng bốn class. Phân tách phụ thuộc vào nơi sở hữu trạng thái, dữ liệu lưu trữ, giao dịch, mô hình truy cập và hợp đồng API.

### 10.1. Bước nhỏ: tách phép tính thuần túy trước

Với ví dụ `calculatePayableVnd()`, sau khi xác nhận công thức hiện tại cần giữ nguyên trong lần refactoring, có thể trích xuất:

```ts
type PricingTerms = Readonly<{
  baseFeeVnd: number;
  discountPercent: number;
}>;

function calculatePayableVnd(terms: PricingTerms): number {
  return Math.round(
    terms.baseFeeVnd * (100 - terms.discountPercent) / 100
  );
}

// Trong CourseEnrollment hiện có:
calculatePayableVnd(): number {
  return calculatePayableVnd({
    baseFeeVnd: this.baseFeeVnd,
    discountPercent: this.discountPercent
  });
}
```

Đây là **hai đoạn mã minh họa vị trí** (hàm đứng ngoài lớp và method đứng bên trong lớp), không phải một file TypeScript hoàn chỉnh có thể dán độc lập. Cách trích xuất giữ nguyên phép tính nhưng làm rõ dữ liệu đầu vào. Nó chưa di chuyển ownership của field, vì chuyển sở hữu trạng thái cần bằng chứng bổ sung.

Những điểm phải kiểm chứng trước khi dùng công thức trong hệ thống thật gồm: đơn vị tiền, số nguyên an toàn, tỷ lệ chiết khấu hợp lệ, quy tắc làm tròn và thời điểm hiệu lực. Nếu yêu cầu mới bổ sung validation hoặc đổi rounding, hãy tách đó thành **thay đổi nghiệp vụ có chủ đích**, tránh làm lẫn với refactoring thuần túy.

### 10.2. Khi cân nhắc Extract Class

Nếu cả ma trận và các bằng chứng khác cho thấy nhóm tính giá có dữ liệu, quy tắc và vòng đời tương đối độc lập, có thể đưa nó vào đối tượng riêng:

```ts
class EnrollmentPricing {
  constructor(
    readonly baseFeeVnd: number,
    readonly discountPercent: number
  ) {}

  payableVnd(): number {
    return Math.round(
      this.baseFeeVnd * (100 - this.discountPercent) / 100
    );
  }
}

class CourseEnrollment {
  constructor(
    readonly studentId: string,
    readonly courseId: string,
    private status: EnrollmentStatus,
    private pricing: EnrollmentPricing
  ) {}

  previewPayableVnd(): number {
    return this.pricing.payableVnd();
  }

  // Các method vòng đời còn lại được giữ theo thiết kế đã xác nhận.
}
```

**Mã này minh họa ranh giới mới, không phải bản thay thế hoàn chỉnh cho lớp ban đầu.** Nếu chuyển các trường vào `EnrollmentPricing`, cần xử lý tương thích constructor, mapping database, serializer, method gọi cũ và các bản ghi đã tồn tại.

Việc thêm một class chỉ tốt hơn nếu nó giảm **sự phụ thuộc giữa các lý do thay đổi** hoặc cải thiện khả năng bảo vệ bất biến. Nếu mọi người dùng đều phải đi qua `CourseEnrollment.getPricing().setDiscountPercent()` để sửa dữ liệu vốn vẫn do lớp ngoài kiểm soát, có thể ta chỉ tạo thêm lớp bao.

### 10.3. Khi chưa nên tách

Có thể giữ lớp hiện tại nếu:

- Các trạng thái tuy nhiều nhưng cùng một bất biến giao dịch khó tách.
- Mọi method thực sự phục vụ một trách nhiệm duy nhất, dù code dài.
- Tách lớp đòi hỏi nhiều setter public, vòng phụ thuộc hoặc cập nhật trạng thái phân tán.
- Không có nhu cầu thay đổi độc lập hoặc test/truy vết hiện tại tốt hơn khi giữ state chung.
- Phần khó bảo trì nằm ở **Long Method** hoặc một thuật toán phức tạp, có thể giải quyết bằng `Extract Function` mà không chuyển quyền sở hữu field.

**Extract Class không phải kết quả tất yếu của một ma trận thưa.**

## 11. Rủi ro khi di chuyển field và method

Một refactoring từ Large Class thường phức tạp hơn việc tách hàm thuần túy, vì có **trạng thái** và **bên gọi**.

| Rủi ro | Tình huống | Điều cần kiểm tra |
| --- | --- | --- |
| Phá bất biến | Method cập nhật `status` nhưng lớp mới vẫn dựa vào trạng thái cũ | Ai sở hữu chuyển trạng thái? Có một điểm kiểm soát nhất quán không? |
| Trùng state | Lớp gốc và lớp tách đều giữ `paidAmountVnd` | Có một nguồn sự thật hay nhiều bản sao cần đồng bộ? |
| Đổi thứ tự tác động | Di chuyển ghi DB ra khỏi transaction hoặc thay thứ tự event | Contract trước/sau, failure path, transaction/outbox |
| Mở rộng API quá mức | Public setter được thêm để lớp tách truy cập field | Có thể truyền snapshot bất biến hoặc operation có ý nghĩa thay vì setter thô không? |
| Phá client | Caller đang gọi method cũ, đọc field qua JSON/ORM | Cần facade/chuyển tiếp và test tương thích không? |
| Nhiều liên kết hai chiều | `Enrollment` biết `Pricing`, `Pricing` lại cần `Enrollment` | Ranh giới trách nhiệm đã đúng chưa, có thể truyền dữ liệu cần thiết không? |
| Thay đổi vòng đời | Trạng thái trước đây được lưu cùng một bản ghi, nay lưu riêng | Bảo đảm nhất quán, cache, migration và khóa đồng thời thế nào? |
| Tối ưu cục bộ | LCOM giảm nhưng số lần gọi giữa các lớp tăng mạnh | Test và chỉ số bảo trì thực tế có cải thiện không? |

Một phương án thường an toàn hơn là **giữ API công khai ở lớp gốc qua giai đoạn chuyển tiếp**, ủy quyền cho thành phần mới, rồi chỉ thay các caller đã xác nhận khi phù hợp. Tuy nhiên, không nên giữ facade vĩnh viễn nếu nó trở thành lớp chỉ chuyển tiếp vô nghĩa.

## 12. Kiểm chứng bằng test theo phạm vi ảnh hưởng

Cần bảo vệ **hành vi hiện tại đã được nghiệp vụ xác nhận** trước khi di chuyển trường hoặc phương thức. Nếu characterization test phát hiện hành vi hiện tại sai, cần phân biệt sửa bug với refactoring thuần túy.

| Hành vi quan trọng | Phép kiểm chứng nên có |
| --- | --- |
| Chuyển `DRAFT` → `ENROLLED` | Trạng thái và thời điểm ghi danh nhất quán; từ chối trạng thái không hợp lệ |
| Hủy ghi danh | Không cho phép chuyển trạng thái sai quy tắc; không làm mất dữ liệu cần lưu |
| Tính học phí | Cùng input cho cùng kết quả và quy tắc làm tròn, gồm ca 0 và ranh giới |
| Ghi nhận thanh toán | Không ghi ở trạng thái không hợp lệ; idempotency/đồng thời được kiểm chứng ở đúng tầng |
| Tạo và ghi nhận thông báo | Nội dung, người nhận, thời điểm và xử lý lặp tuân hợp đồng |
| Tạo receipt/DTO | Field và giá trị trả về giữ tương thích với caller |
| Lưu và tải object | ORM/mapping/serialization vẫn dựng đủ trạng thái, kể cả dữ liệu lịch sử |
| Failure path | Cập nhật một phần thất bại không tạo trạng thái không thể phục hồi |

Một ví dụ test minh họa cho phần tính tiền sau khi trích xuất:

```ts
// Pseudocode: thay expect bằng assertion của framework trong dự án.
expect(calculatePayableVnd({
  baseFeeVnd: 100_000,
  discountPercent: 10
})).toEqual(90_000);

expect(calculatePayableVnd({
  baseFeeVnd: 0,
  discountPercent: 10
})).toEqual(0);
```

Các test này **chỉ kiểm tra phép tính**, chưa chứng minh rằng tách toàn bộ nhóm giá và thanh toán là an toàn. Test lưu trữ, tương thích API, retry và cạnh tranh đồng thời có thể cần thiết nếu refactoring chạm đến những ranh giới đó.

### Chỉ số sau refactoring

Đánh giá những thay đổi đáng quan tâm:

- Đổi một chính sách giá có còn buộc sửa method vòng đời hoặc thông báo không?
- Test cho chính sách giá có chạy độc lập với DB và gateway không?
- Các field đã có chủ sở hữu rõ ràng chưa, hay nhiều lớp vẫn có quyền ghi trực tiếp?
- Số phụ thuộc qua lại, đặc biệt **vòng phụ thuộc và getter/setter chuyển tiếp**, có tăng đáng kể không?
- Những nguyên nhân lỗi bảo trì đã ghi nhận ban đầu có được xử lý không?

Không kết luận thành công chỉ vì lớp gốc giảm từ 500 xuống 200 dòng hoặc LCOM thay đổi theo hướng “đẹp”.

## 13. Quy trình thực hành phân tích một Large Class

Có thể sử dụng quy trình sau trong code review hoặc ticket cải thiện thiết kế:

1. **Xác định khó khăn cụ thể.** Ví dụ “Khi đổi chính sách học phí, lớp ghi danh và job thông báo thường bị ảnh hưởng” rõ hơn “lớp quá dài”.
2. **Liệt kê field và method liên quan.** Tập trung vào thành phần có hành vi và trạng thái; đánh dấu constructor, mapper, getter, serializer riêng.
3. **Lập ma trận R/W.** Xem field nào được từng method đọc/ghi; ghi thêm lời gọi gián tiếp quan trọng.
4. **Khoanh nhóm sơ bộ.** Tìm các cụm phương thức dùng chung state và những method/field cầu nối.
5. **Đối chiếu ngữ nghĩa nghiệp vụ.** Mỗi nhóm bảo vệ bất biến gì, có một lý do thay đổi độc lập không?
6. **Xác nhận caller và lịch sử thay đổi.** Ai cần chức năng nào; các nhóm thay đổi cùng nhau vì nghiệp vụ hay do cấu trúc hiện tại?
7. **Đánh giá rủi ro tách.** Kiểm tra transaction, concurrency, serializer, persistence, API và trạng thái chia sẻ.
8. **Chọn bước refactoring nhỏ nhất có ích.** Thường bắt đầu từ logic thuần túy, sau đó mới chuyển sở hữu state nếu cần.
9. **Khóa hành vi bằng test.** Unit, integration và contract test phù hợp với phạm vi thay đổi.
10. **Đo lại khả năng bảo trì.** Xem nhóm trách nhiệm rõ hơn, phụ thuộc ít hơn và việc thay đổi quy tắc có dễ hơn thật không.

Mẫu ghi chú cho một đề xuất:

```text
Lớp: CourseEnrollment
Vấn đề khi thay đổi: ...
Các nhóm field/method quan sát được:
  - Vòng đời: ...
  - Giá và thanh toán: ...
  - Thông báo: ...
Field/method cầu nối: ...
Bất biến phải giữ: ...
Bằng chứng: ma trận R/W, caller, commit, test, tài liệu ...
Điều chưa biết: ...
Phương án: Extract Function / Extract Class / giữ nguyên ...
Test bảo vệ: ...
Tiêu chí đánh giá: ...
```

## 14. Bài tập: tìm cụm trong lớp quản lý tài khoản học viên

Một hệ thống có lớp `StudentAccount` chứa:

| Field | Ý nghĩa |
| --- | --- |
| `studentId` | Mã học viên |
| `displayName` | Tên hiển thị |
| `email` | Địa chỉ nhận thông báo |
| `passwordHash` | Dữ liệu xác thực |
| `lastLoginAt` | Lần đăng nhập gần nhất |
| `loyaltyPoints` | Điểm thưởng |
| `loyaltyTier` | Hạng khách hàng |
| `preferredLanguage` | Ngôn ngữ thông báo |

Và các method:

- `verifyPassword`: đọc `passwordHash`.
- `recordLogin`: cập nhật `lastLoginAt`.
- `addLoyaltyPoints`: đọc/ghi `loyaltyPoints` và có thể cập nhật `loyaltyTier`.
- `calculateLoyaltyBenefit`: đọc `loyaltyPoints`, `loyaltyTier`.
- `renderWelcomeEmail`: đọc `email`, `displayName`, `preferredLanguage`.
- `toPublicProfile`: đọc `studentId`, `displayName`, `loyaltyTier`.
- `changePassword`: ghi `passwordHash`.

Hãy thực hiện:

1. Lập ma trận method–field với ký hiệu R, W và R/W.
2. Đề xuất những **cụm có thể có**: xác thực, loyalty, thông báo, hồ sơ; nêu ít nhất một method cầu nối.
3. Giải thích vì sao `toPublicProfile` đọc nhiều field **không chứng minh** các trách nhiệm phải ở chung.
4. Nêu hai **bất biến hoặc hợp đồng** cần biết trước khi tách nhóm xác thực và loyalty.
5. Đề xuất một refactoring nhỏ có thể kiểm thử độc lập và một trường hợp **nên giữ nguyên lớp**.
6. Liệt kê phép thử để bảo đảm client đang dùng public profile và quy tắc đăng nhập vẫn hoạt động.

### Gợi ý đối chiếu

- `verifyPassword` và `changePassword` cùng dùng `passwordHash` nên có thể thuộc nhóm xác thực, nhưng phải kiểm tra xử lý hash, credential, security policy và quyền cập nhật.
- `addLoyaltyPoints` và `calculateLoyaltyBenefit` cùng dùng `loyaltyPoints`, `loyaltyTier`; cần làm rõ quy tắc cập nhật hạng và thời điểm hiệu lực.
- `renderWelcomeEmail` thuộc quy tắc trình bày/thông báo; nó có thể đọc một snapshot `displayName`, `email` và `preferredLanguage` mà không sở hữu hồ sơ.
- `toPublicProfile` là **projection/DTO method**, dễ trở thành cầu nối nhiều nhóm nhưng không là bằng chứng để gộp tất cả state.
- `studentId` là định danh dùng chung; nếu dùng nó để buộc mọi cụm dính vào nhau, ma trận sẽ tạo kết luận sai.
- Một bước nhỏ có thể là tách một hàm tính benefit thuần túy **sau khi khóa quy tắc**; chỉ tách lớp xác thực khi đã hiểu vòng đời credential, persistence, API và các caller.

**Không có một đáp án phân lớp duy nhất** chỉ dựa trên danh sách field–method. Một đề xuất tốt phải nêu **bằng chứng, bất biến và chi phí phụ thuộc** của ranh giới đã chọn.

## 15. Ghi nhớ

Khi thấy một lớp lớn, hãy hỏi: **“Những phương thức nào thường sử dụng cùng một nhóm trường, và sự gắn kết đó có phản ánh một trách nhiệm nghiệp vụ cùng bất biến hay không?”** Ma trận R/W và đồ thị hai phía giúp nhận diện các cụm; caller, lịch sử thay đổi và test giúp xác định ý nghĩa thật của từng cụm.

**Không tách lớp vì số dòng, không gộp trách nhiệm vì một field được dùng chung, và không coi chỉ số cohesion là kết luận cuối cùng.** Refactoring có giá trị khi quyền sở hữu dữ liệu rõ hơn, các thay đổi độc lập ít ảnh hưởng nhau hơn, các bất biến vẫn được bảo vệ và khả năng bảo trì thực sự cải thiện.
