# Giữ lớp nhỏ khi cần bảo vệ hợp đồng, vòng đời hoặc ngữ nghĩa

Một reviewer thấy lớp chỉ có 20 dòng và đề nghị xóa: “Lớp này nhỏ quá, gọi thẳng hàm hoặc truyền một chuỗi là được.” Đề nghị ấy đôi khi đúng: có những lớp chỉ chuyển tiếp lời gọi mà không thêm giá trị. Nhưng cũng có những lớp rất nhỏ đang là nơi **duy nhất** ngăn dữ liệu không hợp lệ, giữ thứ tự chuyển trạng thái hoặc cách ly một hợp đồng tích hợp dễ thay đổi. Xóa chúng để giảm số lượng file có thể làm hệ thống **khó bảo trì hơn**, dù tổng số dòng ít đi.

Trong nhóm code smell về **cấu trúc ít giá trị**, dấu hiệu như *Lazy Class*, *Middle Man* hoặc một lớp chỉ giữ dữ liệu thường gợi ý xem lại mức trừu tượng. Chúng **không phải phán quyết rằng lớp nhỏ phải bị loại bỏ**. Tiêu chí quyết định quan trọng hơn là: lớp có bảo vệ một **hợp đồng**, một **vòng đời** hoặc một **ngữ nghĩa** mà các phần còn lại cần dựa vào không?

Bài học này tập trung vào việc nhận diện và **giữ lớp nhỏ khi việc giữ đó có lý do thiết kế xác thực được**. Ta sẽ dùng ví dụ TypeScript, kiểm thử và lịch sử thay đổi để phân biệt cấu trúc có giá trị với cấu trúc thừa; đồng thời xem các kỹ thuật Inline Class, Move Method, Extract Class hoặc thay thế bằng hàm/module phù hợp mà không refactor máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **số dòng, số phương thức hoặc số file** không đủ để kết luận một lớp có giá trị thấp.
2. Phân biệt ba lý do đáng giữ lớp nhỏ: **bảo vệ hợp đồng**, **kiểm soát vòng đời**, **diễn đạt ngữ nghĩa và bất biến**.
3. Nhận ra lớp nhỏ thực sự chỉ làm nhiệm vụ chuyển tiếp, tạo thêm sự gián tiếp mà không có lý do thay đổi độc lập.
4. Đánh giá đề xuất xóa/gộp lớp bằng bằng chứng: caller, test, lỗi thực tế, thay đổi hợp đồng và chi phí chuyển đổi.
5. Thiết kế kiểm thử nhằm chứng minh ranh giới được bảo vệ trước và sau refactoring.

## 1. Phân biệt kích thước với giá trị của một cấu trúc

Một lớp có hai phương thức có thể bảo vệ cả một nguyên tắc nghiệp vụ; một lớp có 100 phương thức có thể chỉ gom đủ loại tiện ích không liên quan. Kích thước cho biết **mức độ mã được viết**, chứ không trực tiếp cho biết **trách nhiệm mà cấu trúc đang sở hữu**.

| Cấu trúc nhỏ quan sát được | Giả thuyết cần kiểm chứng | Kết luận không được vội vàng |
| --- | --- | --- |
| Lớp một trường dữ liệu và một factory. | Có thể là value object bảo vệ bất biến và đơn vị. | “Chỉ bọc một number, chắc chắn thừa.” |
| Adapter hai phương thức chuyển đổi trạng thái. | Có thể cách ly một hợp đồng API phiên bản cũ. | “Chuyển thẳng enum của bên ngoài vào domain được rồi.” |
| Lớp giữ trạng thái, hai thao tác chuyển trạng thái. | Có thể bảo vệ quy tắc vòng đời. | “Đổi thành một chuỗi status sẽ đơn giản hơn.” |
| Lớp nhận một đối tượng rồi gọi lại đúng một hàm. | Có thể là Middle Man hoặc port nhằm thay implementation. | “Mọi lớp chuyển tiếp đều vô dụng.” |
| DTO chỉ chứa ba trường. | Có thể là hợp đồng giao tiếp được version hóa. | “DTO không có hành vi thì nên xóa.” |
| Helper private chỉ một dòng, một caller. | Có thể chỉ tạo thêm bước nhảy khi đọc. | “Giữ helper vì mọi trừu tượng đều tốt.” |

**Giá trị của một lớp nhỏ** có thể nằm ở những điều mà nó **ngăn người khác làm sai**, không chỉ ở số phép tính nó thực hiện. Chẳng hạn, một type mang tên **RefundableAmountVnd** giúp người đọc hiểu đơn vị và ý nghĩa, còn một adapter biết chính xác cách phiên dịch trạng thái từ đối tác giúp domain không cần hiểu giao thức của đối tác.

Ngược lại, một tên nghe có vẻ quan trọng không tự chứng minh lớp đáng giữ. **OrderManagerFacade** chỉ gọi **orderService.confirm()** có thể là trung gian thừa nếu không có hợp đồng, chính sách, khả năng thay thế hoặc ranh giới thực sự.

### 1.1. Ba câu hỏi chính

Khi cân nhắc giữ hay xóa lớp nhỏ, hãy hỏi:

1. **Hợp đồng:** Nếu bỏ lớp này, những thành phần nào sẽ phải biết chi tiết định dạng, phiên bản, ngoại lệ, đơn vị hoặc trách nhiệm tích hợp?
2. **Vòng đời:** Nếu bỏ lớp này, ai còn bảo đảm thứ tự hành động, chuyển trạng thái hợp lệ hoặc tài nguyên được đóng đúng cách?
3. **Ngữ nghĩa:** Nếu bỏ lớp này, những giá trị nào sẽ quay lại thành string/number/boolean dễ nhầm, và bất biến nào sẽ bị lặp ở caller?

Câu trả lời phải dựa trên **hành vi và bằng chứng**, không chỉ dựa trên dự đoán về tương lai.

## 2. Trường hợp thứ nhất: lớp nhỏ bảo vệ hợp đồng

Một **hợp đồng** có thể là tên và kiểu trường JSON, mã trạng thái của đối tác, giao diện plugin, thông điệp sự kiện hoặc chữ ký thư viện công khai. Các hợp đồng này có thể thay đổi theo chu kỳ khác với mô hình nghiệp vụ bên trong.

Giả sử hệ thống giao hàng lưu trạng thái nội bộ:

- **QUEUED**: đơn đã xếp hàng chờ bàn giao.
- **HANDED_TO_CARRIER**: đơn đã được bàn giao cho hãng vận chuyển.
- **CANCELLED**: đơn đã hủy.

Một đối tác phiên bản V1 lại dùng chuỗi **pending**, **shipped**, **canceled**. Sự ánh xạ được xác nhận trong ví dụ là một–một. Đây là *hợp đồng minh họa*, không phải tên trạng thái bắt buộc của một hệ thống ngoài cụ thể.

### 2.1. Cách không có ranh giới: logic giao thức lọt vào domain

~~~typescript
type DeliveryStatus =
  | "QUEUED"
  | "HANDED_TO_CARRIER"
  | "CANCELLED";

function updateDeliveryFromPartner(rawStatus: string): DeliveryStatus {
  if (rawStatus === "pending") return "QUEUED";
  if (rawStatus === "shipped") return "HANDED_TO_CARRIER";
  if (rawStatus === "canceled") return "CANCELLED";

  // Giá trị không biết bị âm thầm coi là đang chờ.
  return "QUEUED";
}
~~~

Nếu phép chuyển đổi này xuất hiện trong handler, domain service và job đồng bộ, mỗi nơi sẽ phải biết mã trạng thái V1. Khi đối tác ra V2, hệ thống có nguy cơ phải sửa nhiều nơi hoặc bỏ sót một trường hợp. Ngoài ra, việc coi mọi mã lạ là **QUEUED** có thể che dữ liệu sai.

**Điều cần kiểm chứng trước khi đổi:** mã lạ hiện tại được phép dùng default hay phải bị từ chối? Nếu đang tồn tại default nhưng đặc tả yêu cầu từ chối, thay đổi đó là **sửa hành vi có chủ đích**, không chỉ Rename hoặc Extract Class.

### 2.2. Giữ một adapter nhỏ có trách nhiệm rất rõ

~~~typescript
type PartnerDeliveryStatusV1 =
  | "pending"
  | "shipped"
  | "canceled";

class PartnerDeliveryStatusV1Adapter {
  fromWire(raw: unknown): DeliveryStatus {
    switch (raw) {
      case "pending":
        return "QUEUED";
      case "shipped":
        return "HANDED_TO_CARRIER";
      case "canceled":
        return "CANCELLED";
      default:
        throw new Error("UNSUPPORTED_PARTNER_DELIVERY_STATUS_V1");
    }
  }

  toWire(status: DeliveryStatus): PartnerDeliveryStatusV1 {
    switch (status) {
      case "QUEUED":
        return "pending";
      case "HANDED_TO_CARRIER":
        return "shipped";
      case "CANCELLED":
        return "canceled";
      default: {
        const unreachable: never = status;
        throw new Error("UNSUPPORTED_DOMAIN_DELIVERY_STATUS: " +
          String(unreachable));
      }
    }
  }
}
~~~

Lớp **PartnerDeliveryStatusV1Adapter** không dài. Nhưng nó nói rõ ba điều:

- Hệ thống nội bộ **không phải dùng trực tiếp** chuỗi giao thức bên ngoài.
- Cách dịch có **phiên bản hợp đồng V1** được đặt tên rõ.
- Giá trị không biết **không âm thầm trở thành một trạng thái hợp lệ** trong hợp đồng minh họa này.

Khi V2 đổi mã trạng thái hoặc có thêm trường mới, có thể tạo adapter V2 hoặc sửa phần chuyển đổi phù hợp mà không kéo toàn bộ nghiệp vụ vào chi tiết giao thức. **Sự cách ly thay đổi** là giá trị, không phải số dòng code.

### 2.3. Lớp hay hàm trong module?

Một adapter không có state như trên **không bắt buộc** phải là class. Một module chứa **parsePartnerDeliveryStatusV1** và **serializePartnerDeliveryStatusV1** cũng có thể bảo vệ hợp đồng tương đương nếu đó là quy ước codebase.

Giữ **class nhỏ** có lý khi hệ thống đang tiêm adapter qua một port, cần nhiều implementation theo phiên bản, cần kiểm soát dependency hoặc lớp là phần của một API ổn định. Nếu không có nhu cầu ấy và chỉ có một caller, **hàm có tên trong module đúng trách nhiệm** có thể đơn giản hơn.

**Ý chính:** bảo vệ **ranh giới hợp đồng** mới là mục tiêu; giữ hình thức class chỉ khi hình thức đó phục vụ ranh giới. Đừng giữ class chỉ vì “kiến trúc phải có class”, cũng đừng xóa một adapter bảo vệ hợp đồng chỉ vì nó ngắn.

### 2.4. Bằng chứng để giữ adapter nhỏ

| Bằng chứng | Ý nghĩa |
| --- | --- |
| Hai hệ thống dùng tên và ý nghĩa trạng thái khác nhau. | Có ranh giới dịch nghĩa thật, không phải đổi tên thuần túy. |
| Có consumer ngoài hoặc version của giao thức. | Xóa adapter có thể khiến thay đổi V2 lan vào domain. |
| Test hợp đồng bắt lỗi mã lạ hoặc ánh xạ sai. | Trách nhiệm có thể kiểm chứng độc lập. |
| Lịch sử thay đổi có các lần sửa mapping. | Ranh giới này có lý do thay đổi khác nghiệp vụ nội bộ. |
| Caller không cần biết trường hoặc giá trị wire. | Adapter thực sự giảm kết dính. |

Nếu không có các dấu hiệu đó, reviewer có quyền hỏi liệu lớp chỉ tạo thêm một điểm nhảy đọc mã hay không.

## 3. Trường hợp thứ hai: lớp nhỏ bảo vệ vòng đời

Một **vòng đời** mô tả các trạng thái được phép và các chuyển tiếp hợp lệ. Các trạng thái thường không phải những string độc lập có thể gán tùy ý. Nếu đối tượng được phép chuyển từ **PENDING** sang **APPROVED** hoặc **REJECTED**, nhưng không được phê duyệt lại sau khi đã đóng, đó là một **bất biến hành vi**.

Giả sử có đối tượng **RefundReview** đại diện bước *xét duyệt yêu cầu hoàn tiền*. Việc **phê duyệt review** chỉ có nghĩa quyết định xét duyệt được ghi nhận trong bộ nhớ; **không có nghĩa tiền đã được hoàn**, không tự gọi ngân hàng hay nhà cung cấp thanh toán.

### 3.1. Phiên bản dùng string tự do

~~~typescript
type ReviewStatus = "PENDING" | "APPROVED" | "REJECTED";

type RefundReviewRecord = {
  requestId: string;
  status: ReviewStatus;
};

function approveReview(record: RefundReviewRecord): void {
  record.status = "APPROVED";
}

function rejectReview(record: RefundReviewRecord): void {
  record.status = "REJECTED";
}
~~~

Mã trên cho phép:

~~~typescript
const record: RefundReviewRecord = {
  requestId: "refund-123",
  status: "PENDING"
};

approveReview(record);
rejectReview(record); // Chuyển APPROVED sang REJECTED không bị chặn.
~~~

Các hàm chỉ cập nhật chuỗi, không kiểm tra **một review chỉ được đóng một lần**. Nếu nhiều caller tự sửa record.status, bất biến phải được lặp ở mọi nơi.

### 3.2. Một lớp nhỏ kiểm soát chuyển tiếp

~~~typescript
class RefundReview {
  private statusValue: ReviewStatus = "PENDING";

  constructor(public readonly requestId: string) {
    if (requestId.trim() === "") {
      throw new Error("REFUND_REQUEST_ID_REQUIRED");
    }
  }

  get status(): ReviewStatus {
    return this.statusValue;
  }

  approve(): void {
    this.finish("APPROVED");
  }

  reject(): void {
    this.finish("REJECTED");
  }

  private finish(next: "APPROVED" | "REJECTED"): void {
    if (this.statusValue !== "PENDING") {
      throw new Error("REFUND_REVIEW_ALREADY_CLOSED");
    }

    this.statusValue = next;
  }
}
~~~

Lớp này ngắn và có ít hành vi, nhưng nó làm rõ **một quy tắc vòng đời**:

~~~text
               ┌───────────┐
               │  PENDING  │
               └─────┬─────┘
             approve │ reject
              ┌──────┴──────┐
              ▼             ▼
        ┌──────────┐  ┌──────────┐
        │ APPROVED │  │ REJECTED │
        └──────────┘  └──────────┘

Không có chuyển tiếp hợp lệ từ trạng thái kết thúc
trở lại PENDING hoặc sang trạng thái kết thúc còn lại.
~~~

Khi người bảo trì gọi **review.approve()**, hành vi bị ràng buộc bởi trạng thái hiện tại. Không cần nhớ gọi **if (status === "PENDING")** ở mọi caller. **Ít dòng code vẫn có thể bảo vệ một cam kết quan trọng.**

### 3.3. Giới hạn: vòng đời trong bộ nhớ không thay giao dịch

Không nên tuyên bố lớp trên tự giải quyết cạnh tranh hoặc tính bền vững dữ liệu. Hai tiến trình có thể cùng nạp bản ghi **PENDING** và cùng kết thúc ở hai trạng thái khác nhau trong bộ nhớ.

Trong hệ thống thật, khi ghi xuống cơ sở dữ liệu có thể cần **optimistic locking**, version hoặc một cập nhật có điều kiện:

~~~sql
UPDATE refund_reviews
SET status = 'APPROVED'
WHERE request_id = :requestId
  AND status = 'PENDING';
~~~

Nếu chỉ có **một dòng được cập nhật**, thao tác mới thắng quyền chuyển trạng thái theo điều kiện minh họa; nếu không có dòng nào, cần đọc lại tình trạng hoặc trả kết quả xung đột phù hợp. Ví dụ SQL này không bao gồm đầy đủ phân quyền, transaction hay phát sự kiện. Với yêu cầu idempotency, cũng cần định nghĩa cách xử lý việc gọi lại cùng quyết định, thay vì mặc định mọi lần gọi lại đều phải báo lỗi.

**Ranh giới đúng:** RefundReview diễn đạt quy tắc chuyển trạng thái của một bản thể; application service và repository bảo vệ cập nhật bền vững, cạnh tranh và các side effect bên ngoài.

### 3.4. Một lớp vòng đời nhỏ có đáng giữ khi trạng thái chỉ có hai giá trị?

Có thể có. Hai trạng thái **OPEN/CLOSED** cũng đủ để đặt ra quy tắc quan trọng như chỉ được đóng một lần, không ghi sau khi đóng hoặc bắt buộc giải phóng tài nguyên. Nhưng nếu chỉ có một cờ **isClosed** được đọc một lần, không có bất biến và không có nhiều caller, một class riêng có thể không tạo đủ giá trị.

Cần kiểm tra **điều lớp bảo đảm**, không chỉ số trạng thái.

## 4. Trường hợp thứ ba: lớp nhỏ bảo vệ ngữ nghĩa

Một **number** có thể là số tiền VND, số cent, tỷ lệ phần trăm, thời lượng mili giây, số lượng sản phẩm hoặc điểm tọa độ. Nếu các giá trị ấy đi qua nhiều tầng chỉ dưới dạng number, trình biên dịch không thể tự hiểu chúng có cùng đơn vị hay cùng điều kiện hợp lệ.

Một lớp nhỏ có thể mang **ngữ nghĩa ổn định**, bảo vệ bất biến và ngăn các phép toán thiếu ý nghĩa. Đây là cách đối phó với một số biểu hiện của **Primitive Obsession**, nhưng không đồng nghĩa mọi number đều cần wrapper.

### 4.1. Ví dụ giá trị tiền VND không âm

Giả sử trong một ca sử dụng, **giá trị khoản phí** bắt buộc là số nguyên an toàn và không âm. Ta đặt tên riêng cho loại giá trị ấy:

~~~typescript
class NonNegativeVnd {
  private constructor(public readonly amount: number) {}

  static of(amount: number): NonNegativeVnd {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_NON_NEGATIVE_VND");
    }

    return new NonNegativeVnd(amount);
  }

  add(other: NonNegativeVnd): NonNegativeVnd {
    return NonNegativeVnd.of(this.amount + other.amount);
  }
}
~~~

Một class chỉ có factory, một trường và phép cộng vẫn có thể mang lại giá trị:

- **Tên loại** nói rõ đơn vị VND và điều kiện **không âm**.
- Factory **of** chặn số âm, không nguyên, NaN hoặc số nguyên không an toàn.
- **add** kiểm tra lại bất biến của kết quả, kể cả khi phép cộng vượt phạm vi số nguyên an toàn.
- Caller không cần lặp lại **Number.isSafeInteger** và kiểm tra âm ở từng điểm sử dụng.

~~~typescript
const shippingFee = NonNegativeVnd.of(30_000);
const handlingFee = NonNegativeVnd.of(5_000);
const totalFee = shippingFee.add(handlingFee);

console.log(totalFee.amount); // 35000

// NonNegativeVnd.of(-1) sẽ ném lỗi.
~~~

Trong TypeScript, **private constructor** giúp kiểm soát cách tạo đối tượng ở thời điểm kiểm tra kiểu. Tuy nhiên, dữ liệu JSON và JavaScript bên ngoài vẫn phải qua kiểm tra runtime; ép kiểu không an toàn có thể phá hàng rào kiểu tĩnh. **NonNegativeVnd** cũng chỉ phù hợp cho miền giá trị **không âm**. Nếu nghiệp vụ cần số dư âm, điều chỉnh tiền hoặc nhiều loại tiền tệ, nên thiết kế loại khác hoặc một Money value object với hợp đồng phù hợp, không mở rộng tùy tiện tên và bất biến hiện có.

### 4.2. Ngữ nghĩa không phải lúc nào cũng được bảo vệ hoàn toàn chỉ bằng class

**NonNegativeVnd** không biết khoản tiền đó là **phí vận chuyển**, **phí xử lý** hay **khoản hoàn**. Nếu hai vai trò đều cùng kiểu NonNegativeVnd, caller vẫn có thể truyền nhầm hai đối số. Có thể sử dụng **parameter object có tên** hoặc loại miền riêng khi cần bảo vệ thêm vai trò.

Tương tự, lớp chỉ giữ **startMs** và **endMs** nhưng không kiểm tra thứ tự có thể không tăng an toàn nhiều. Một **DeliveryWindow** có factory và phương thức **contains/overlaps** theo quy ước biên đã xác nhận có giá trị rõ hơn một object chỉ bọc hai number mà caller vẫn tự kiểm tra mọi nơi.

### 4.3. Khi kiểu nguyên thủy vẫn là đủ

Nếu một hàm private chỉ tính diện tích hình chữ nhật trong một đoạn mã ngắn và đơn vị đã rõ, việc tạo ba class **Width**, **Height**, **Area** có thể làm tăng gánh nặng đọc mã không cần thiết. Một alias, tên biến có đơn vị hoặc type chung đơn giản có thể đủ.

Hãy lựa chọn mô hình theo **rủi ro truyền nhầm, bất biến cần bảo vệ, tần suất dùng lại và chi phí bảo trì**, không theo khẩu hiệu “mọi primitive đều là smell”.

## 5. Phân biệt lớp có giá trị với Lazy Class và Middle Man

**Lazy Class** là tín hiệu một lớp không làm đủ việc để biện minh cho mức gián tiếp mà nó tạo ra. **Middle Man** thường mô tả cấu trúc chỉ chuyển tiếp lời gọi mà không có vai trò rõ. Nhưng “không nhiều code” và “chỉ có một phương thức” chưa đủ để phân loại.

### 5.1. Lớp nhỏ có ranh giới rõ

~~~typescript
interface ShippingRatePolicy {
  calculateRate(order: Order): number;
}

class FixedShippingRatePolicy implements ShippingRatePolicy {
  calculateRate(_order: Order): number {
    return 30_000;
  }
}
~~~

Các kiểu **Order** và hợp đồng **ShippingRatePolicy** trong ví dụ chỉ mang tính minh họa. Một implementation rất ngắn vẫn có thể đáng giữ khi hệ thống có các chính sách giá thay thế được, có test hợp đồng chung, và nơi gọi phụ thuộc vào port thay vì một cách tính cụ thể.

Nhưng nếu hệ thống chỉ có một nơi gọi, không có yêu cầu thay thế, không có dependency inversion thực chất và tên lớp chỉ bọc một hằng số, giữ class có thể là **chi phí gián tiếp không đáng có**. Giá trị không đến từ việc implements interface, mà từ **nhu cầu và lợi ích thực tế**.

### 5.2. Ví dụ trung gian có thể không cần thiết

~~~typescript
class DeliveryHelper {
  constructor(private readonly service: DeliveryService) {}

  confirm(orderId: string): Promise<void> {
    return this.service.confirm(orderId);
  }
}
~~~

Nếu **DeliveryHelper** chỉ gọi đúng **DeliveryService.confirm** và không bảo vệ hợp đồng, kiểm soát vòng đời, thực hiện mapping hoặc tạo điểm thay thế cần thiết, caller có thể gọi service trực tiếp. Khi đó **Remove Middle Man** hoặc **Inline Class** có thể giúp giảm một tầng điều hướng.

**Nhưng** nếu lớp có trách nhiệm xác thực quyền, áp dụng timeout, chuyển đổi API phiên bản, bảo vệ một port công khai hoặc ranh giới giao dịch, không nên xóa chỉ vì thân hàm ngắn. Hãy kiểm tra nó có thực hiện đúng trách nhiệm ấy hay chỉ mang tên mô tả mà không làm gì.

### 5.3. Bảng quyết định nhanh

| Tình huống | Vì sao có thể giữ lớp nhỏ? | Khi nào nên cân nhắc xóa/gộp? |
| --- | --- | --- |
| Adapter giao tiếp đối tác V1 | Cách ly mã wire, lỗi, phiên bản và hợp đồng ngoài. | Một hàm thuần nội bộ duy nhất, không có lợi ích từ class hoặc injection. |
| Value object NonNegativeVnd | Bảo vệ đơn vị và bất biến ở nhiều caller. | Chỉ một phép tính cục bộ, giá trị không có bất biến riêng. |
| RefundReview | Kiểm soát trạng thái và chuyển tiếp hợp lệ. | Không có vòng đời thực, chỉ giữ một chuỗi được đọc một lần. |
| Port và implementation nhỏ | Cách ly phụ thuộc hoặc hỗ trợ nhiều implementation đã có. | Interface giả định tương lai, không có lý do thay đổi hoặc test hợp đồng. |
| DTO cho API công khai | Bảo vệ tên trường, phiên bản và tương thích client. | DTO nội bộ dư thừa, chỉ chuyển qua lại với cùng cấu trúc không thêm giá trị. |
| Delegate thuần một dòng | Có thể là façade hợp đồng ổn định. | Không có contract hoặc side effect bổ sung, mọi caller có thể đi trực tiếp. |

## 6. Hợp đồng, vòng đời và ngữ nghĩa có thể chồng lên nhau

Một lớp nhỏ có thể cùng lúc bảo vệ nhiều điều:

~~~mermaid
flowchart TD
  A["Lớp nhỏ"] --> B["Hợp đồng"]
  A --> C["Vòng đời"]
  A --> D["Ngữ nghĩa"]
  B --> E["Phiên bản, định dạng, lỗi, API"]
  C --> F["Trạng thái, chuyển tiếp, tài nguyên"]
  D --> G["Đơn vị, bất biến, phép toán hợp lệ"]
~~~

Ví dụ một **PaymentAttempt** có thể vừa mang ID và trạng thái miền, vừa bảo vệ chuyển tiếp, vừa được serialize qua một API phiên bản. Nhưng không nên vì vậy mà dồn tất cả mapping wire, truy vấn database và gọi cổng thanh toán vào PaymentAttempt.

**Nguyên tắc thiết kế:** lớp sở hữu những quy tắc làm nên khái niệm của nó; ranh giới tích hợp và điều phối vẫn có thể cần thành phần riêng. Một lớp nhỏ có **trách nhiệm nhất quán** thường dễ kiểm thử, dễ thay đổi hơn một lớp lớn ôm nhiều lý do thay đổi.

## 7. Xác định giá trị bằng phép thử “nếu xóa lớp thì sao?”

Khi một reviewer đề nghị **Inline Class**, đừng chỉ hỏi “lớp này có bao nhiêu dòng?”. Hãy mô phỏng luồng sau khi xóa:

1. **Ai kiểm tra dữ liệu?** Caller sẽ nhận string/number thô và phải tự biết tập mã, đơn vị hoặc điều kiện biên không?
2. **Ai kiểm soát trạng thái?** Có còn một nơi duy nhất quyết định được chuyển từ PENDING sang APPROVED không?
3. **Ai biết giao thức ngoài?** Mã trạng thái V1 của đối tác có tràn vào domain hoặc các service khác không?
4. **Khi thay yêu cầu, sửa bao nhiêu nơi?** Đổi ngưỡng hoặc mapping có làm tăng số file/caller phải đụng tới không?
5. **Test nào mất ý nghĩa?** Có bất biến hoặc hợp đồng đang được kiểm tra độc lập mà sau khi xóa trở nên khó kiểm thử hơn không?
6. **Độ khó theo dấu mã thay đổi ra sao?** Một lớp trung gian làm người đọc phải nhảy thêm file hay giúp họ tìm đúng điểm chịu trách nhiệm?

Phép thử phản chứng này không mặc định đáp án phải giữ lớp. Nếu sau khi bỏ class, hệ thống vẫn giữ được hợp đồng ở **một hàm/module nhỏ**, không còn thêm phụ thuộc và caller rõ hơn, refactor có thể là cải thiện thật.

### 7.1. Một phép đo thay đổi giả định

Giả sử đối tác đổi **shipped** thành **dispatched** ở phiên bản V2.

- **Có adapter:** thay đổi được khoanh vùng tại adapter V2 hoặc cách chọn phiên bản; domain tiếp tục dùng **HANDED_TO_CARRIER**.
- **Không có adapter:** nhiều handler, job hoặc domain service có thể phải biết cả hai giá trị wire.

Nếu dự án thực tế chỉ có một call site và một phép chuyển đổi rất nhỏ, một hàm có tên có thể đạt hiệu quả tương đương class. Cần đo **điểm bị ảnh hưởng bởi thay đổi**, không đo riêng số lớp.

## 8. Viết test chứng minh giá trị của lớp nhỏ

### 8.1. Test hợp đồng adapter

~~~typescript
describe("PartnerDeliveryStatusV1Adapter", () => {
  const adapter = new PartnerDeliveryStatusV1Adapter();

  it("maps V1 status to domain without leaking wire codes", () => {
    expect(adapter.fromWire("pending")).toBe("QUEUED");
    expect(adapter.fromWire("shipped"))
      .toBe("HANDED_TO_CARRIER");
    expect(adapter.fromWire("canceled")).toBe("CANCELLED");
  });

  it("rejects unknown V1 status", () => {
    expect(() => adapter.fromWire("delivered")).toThrow(
      "UNSUPPORTED_PARTNER_DELIVERY_STATUS_V1"
    );
  });

  it("maps domain statuses back to the V1 contract", () => {
    expect(adapter.toWire("HANDED_TO_CARRIER")).toBe("shipped");
  });
});
~~~

Các test theo phong cách Jest/Vitest. Chúng nói rõ **hợp đồng độc lập** của adapter. Nếu đổi cách tổ chức class nhưng giữ hợp đồng, test có thể tiếp tục dùng được. Nếu một trạng thái mới xuất hiện, test và biên dịch phải buộc nhóm xem xét cách dịch.

Đối với API công khai, có thể cần test thêm cấu trúc JSON, mã lỗi, trường bắt buộc và version; test unit của adapter không thay thế contract test với hệ thống ngoài.

### 8.2. Test vòng đời

~~~typescript
describe("RefundReview", () => {
  it("starts pending and allows one approval", () => {
    const review = new RefundReview("refund-1");

    expect(review.status).toBe("PENDING");
    review.approve();
    expect(review.status).toBe("APPROVED");
  });

  it("does not allow a different terminal decision later", () => {
    const review = new RefundReview("refund-2");

    review.reject();
    expect(() => review.approve())
      .toThrow("REFUND_REVIEW_ALREADY_CLOSED");
    expect(review.status).toBe("REJECTED");
  });

  it("rejects an empty request identifier", () => {
    expect(() => new RefundReview("  ")).toThrow(
      "REFUND_REQUEST_ID_REQUIRED"
    );
  });
});
~~~

Test này bảo vệ **bất biến trong bộ nhớ**. Nếu cần bảo vệ **một quyết định thắng** khi hai yêu cầu đồng thời cập nhật cùng bản ghi, còn phải có integration test cho repository/giao dịch. Không dùng test class nhỏ để tuyên bố đã giải quyết concurrency.

### 8.3. Test ngữ nghĩa và giá trị biên

~~~typescript
describe("NonNegativeVnd", () => {
  it("adds two amounts while retaining VND units", () => {
    const a = NonNegativeVnd.of(30_000);
    const b = NonNegativeVnd.of(5_000);

    expect(a.add(b).amount).toBe(35_000);
  });

  it("rejects negative, fractional and non-finite values", () => {
    expect(() => NonNegativeVnd.of(-1)).toThrow();
    expect(() => NonNegativeVnd.of(1.5)).toThrow();
    expect(() => NonNegativeVnd.of(Number.NaN)).toThrow();
    expect(() => NonNegativeVnd.of(Infinity)).toThrow();
  });

  it("rejects an unsafe result when values are added", () => {
    const maximum = NonNegativeVnd.of(Number.MAX_SAFE_INTEGER);
    const one = NonNegativeVnd.of(1);

    expect(() => maximum.add(one)).toThrow();
  });
});
~~~

Nếu quyết định thay class bằng module và các hàm thuần, **bất biến trong test vẫn phải được bảo vệ**. Hình thức code có thể thay đổi, nhưng ý nghĩa của giá trị không được mất.

## 9. Những điều test xanh chưa chứng minh

Một bộ test unit của lớp nhỏ là cần thiết, nhưng không tự động chứng minh **lớp phải tồn tại dưới dạng class**. Những cách tổ chức khác vẫn có thể thỏa cùng test hợp đồng:

- **Một module chứa hai hàm chuyển đổi** thay cho class adapter không trạng thái.
- **Một factory và kiểu bất biến** thay cho value object có phương thức, nếu ngôn ngữ và codebase phù hợp.
- **Một state machine thuần** trả trạng thái tiếp theo thay cho đối tượng mutable, nếu hành vi không cần identity và vòng đời object.

Vì vậy, test chứng minh **hợp đồng cần bảo vệ**; quyết định dùng class hay module còn dựa trên độ kết dính, cách tiêm phụ thuộc, tính nhất quán của codebase và chi phí chuyển đổi.

Cần phân biệt hai câu hỏi: **“Có cần ranh giới bảo vệ hành vi này không?”** và **“Ranh giới ấy có nên được thể hiện bằng class này không?”** Trả lời “có” cho câu thứ nhất không tự động trả lời “có” cho câu thứ hai.

## 10. Các trường hợp không nên giữ lớp nhỏ chỉ vì dự đoán

### 10.1. Thiết kế cho một khả năng chưa có bằng chứng

Một lớp **FuturePricingStrategy** chỉ gọi một hàm cố định, không có biến thể khác, không có test hợp đồng hoặc yêu cầu thay thế rõ ràng. Đó có thể là trừu tượng hóa sớm.

**Cách đánh giá:** yêu cầu thực tế nào cần điểm thay thế? Nếu không có, một hàm có tên trong module chính sách có thể đủ. Không nên tạo interface và class cho mỗi phép tính đơn giản chỉ vì “sau này có thể thay đổi”.

### 10.2. Class chỉ giữ hai giá trị, không có bất biến hoặc hành vi

~~~typescript
class PairOfStrings {
  constructor(
    public first: string,
    public second: string
  ) {}
}
~~~

Nếu **first/second** không thể hiện khái niệm có tên, không bảo vệ gì và chỉ được tạo ở một nơi rồi bỏ, class này có thể không có nhiều giá trị. Đặt tên theo nghĩa (**sender/recipient**, **start/end**) và xem liệu nhóm dữ liệu thực sự có ràng buộc nào đáng mô hình hóa.

### 10.3. Chuyển tiếp một lời gọi mà không có hợp đồng riêng

Một façade nhận input rồi chuyển nguyên vẹn sang service, không thêm quy tắc hoặc ranh giới. Nếu bỏ façade giúp caller hiểu rõ hơn mà không gây phụ thuộc sai tầng, **Remove Middle Man** là ứng viên hợp lý.

### 10.4. Class giữ hằng số được dùng một lần

~~~typescript
class DefaultPageSize {
  value(): number {
    return 20;
  }
}
~~~

Nếu đây chỉ là hằng số cấu hình dùng một nơi, class có thể phức tạp hơn cần thiết. Có thể dùng hằng số có tên hoặc cấu hình tường minh. Nhưng nếu giá trị 20 là **ngưỡng nghiệp vụ có phiên bản hoặc validation**, hãy đặt nó đúng chủ sở hữu, không đánh đồng hằng số với policy.

## 11. Các sai lầm khi gộp/xóa lớp nhỏ

### 11.1. Xóa adapter, để logic giao thức lan vào domain

Từ chỗ domain chỉ biết **HANDED_TO_CARRIER**, nhiều nơi phải biết **shipped**. Đổi giao thức V2 sẽ kéo theo sửa đổi lan rộng.

**Hướng tránh:** giữ một ranh giới dịch nghĩa có tên, có test hợp đồng; hình thức có thể là class hoặc module đúng trách nhiệm.

### 11.2. Xóa state object, để mọi caller gán trạng thái

Hệ thống không còn một nơi duy nhất kiểm tra chuyển tiếp. Một request đã APPROVED vẫn có thể bị đổi sang REJECTED.

**Hướng tránh:** giữ một nơi kiểm soát bất biến vòng đời và bảo vệ update bền vững ở repository.

### 11.3. Xóa value object, quay về number không đơn vị

Các hàm bắt đầu nhận **amount** không rõ là VND hay cent, số âm có cho phép hay không. Validation bị nhân bản hoặc bỏ qua.

**Hướng tránh:** giữ tên và ràng buộc miền, có thể bằng value object hoặc cơ chế kiểu/factory thích hợp.

### 11.4. Giữ lớp nhỏ bằng cách nhét thêm trách nhiệm vào nó

Để tránh bị gọi là Lazy Class, nhóm đưa database access, gửi email và tạo báo cáo vào lớp **RefundReview**. Lớp trở nên dài hơn nhưng mất tính kết dính, có thể thành **Large Class** hoặc vi phạm hướng phụ thuộc.

**Hướng tránh:** không “làm cho lớp bận hơn” chỉ để hợp thức hóa nó. Giá trị nằm ở trách nhiệm rõ, không ở số phương thức.

### 11.5. Nhầm hợp đồng tích hợp với bất biến miền

Một đối tác có mã trạng thái riêng không có nghĩa domain phải đổi enum theo đối tác. Ngược lại, một mapping chỉ dùng trong bản xuất CSV có thể không xứng đáng thành domain entity.

**Hướng tránh:** phân định **hợp đồng wire**, **mô hình miền** và **use case** rõ ràng.

### 11.6. Kết luận dựa vào số file hoặc tỷ lệ code coverage

Một lớp có một phương thức, được gọi ít và có coverage cao chưa chắc đáng giữ; một lớp có ba dòng nhưng dùng làm ranh giới API công khai có thể đáng giữ. Coverage chỉ biết test đã chạy những đường nào, không chứng minh thiết kế đúng.

## 12. Liên hệ các code smell khác

Một quyết định gộp lớp có thể làm giảm một dấu hiệu nhưng tăng dấu hiệu khác.

| Code smell | Liên hệ với lớp nhỏ có giá trị |
| --- | --- |
| **Long Method** | Xóa một object sở hữu bất biến có thể đẩy toàn bộ validation vào một phương thức dài. |
| **Large Class** | Gộp nhiều lớp nhỏ có trách nhiệm độc lập vào một service dễ tạo một lớp nhiều lý do thay đổi. |
| **Duplicate Code** | Bỏ một nơi sở hữu quy tắc có thể khiến caller lặp cùng kiểm tra hoặc mapping. |
| **Feature Envy** | Chuyển hành vi nội tại khỏi value object có thể khiến helper ngoài đọc nhiều trường để quyết định thay nó. |
| **Shotgun Surgery** | Không có adapter hoặc policy có chủ sở hữu, mỗi lần đổi hợp đồng phải sửa ở nhiều nơi. |
| **Primitive Obsession** | Bỏ value object có thể trả về các string/number không được bảo vệ ngữ nghĩa. |
| **Middle Man / Lazy Class** | Lớp chỉ chuyển tiếp, không có ranh giới hoặc hành vi bảo vệ, có thể là cấu trúc thừa. |

Các mối quan hệ trên chỉ là **giả thuyết chẩn đoán**. Không phải cứ thấy class nhỏ là có Lazy Class; cũng không phải cứ có value object là đã loại bỏ Primitive Obsession ở mọi caller. Cần kiểm tra ngữ cảnh và hậu quả bảo trì.

## 13. Quy trình quyết định giữ hay xóa lớp nhỏ

### Bước 1 — Viết trách nhiệm bằng một câu

Trả lời: “Lớp này tồn tại để **bảo vệ điều gì**?” Ví dụ:

- PartnerDeliveryStatusV1Adapter: dịch hợp đồng trạng thái của đối tác V1 sang ngữ nghĩa miền.
- RefundReview: bảo vệ một lần ra quyết định xét duyệt từ PENDING.
- NonNegativeVnd: bảo vệ số tiền VND nguyên không âm và các phép toán giữ bất biến.
- DeliveryHelper: chuyển tiếp lời gọi xác nhận đơn.

Nếu không thể nêu một trách nhiệm có thật và kiểm chứng được, nên xem xét cấu trúc có đang tạo gián tiếp vô ích không.

### Bước 2 — Tìm caller và ranh giới sử dụng

Ai tạo lớp? Ai gọi các phương thức? Có consumer ngoài, nhiều phiên bản, dependency injection, đặc tả nghiệp vụ hoặc tác vụ đồng thời không? Lớp được sử dụng như **đơn vị khái niệm** hay chỉ như bước trung gian?

### Bước 3 — Nêu phản ví dụ khi loại bỏ

Chọn những tình huống xấu có khả năng xảy ra:

- Mã đối tác **unknown** được nhận thành trạng thái hợp lệ.
- Refund review đã APPROVED lại được REJECTED.
- Số tiền âm hoặc giá trị không an toàn lọt vào phép tính.
- Hai caller dùng khác đơn vị hoặc một bản sao validation lệch ngưỡng.
- Đổi phiên bản API khiến domain biết chuỗi của bên ngoài.

Nếu lớp nhỏ hiện ngăn được những trường hợp ấy, có bằng chứng để giữ **ranh giới**. Nếu chúng vẫn được bảo vệ bằng một cấu trúc đơn giản hơn, cân nhắc hình thức khác.

### Bước 4 — Tạo hoặc xác nhận test hợp đồng

Viết test ở ranh giới bất biến, lỗi và phiên bản; test đầu vào sai, trạng thái kết thúc, kết quả biên và caller. Nếu lớp giữ nghĩa vụ I/O hoặc tài nguyên, cần test tương ứng ở tầng tích hợp.

### Bước 5 — Đánh giá chi phí trừu tượng

Đếm số bước chuyển tiếp, số loại phải hiểu, độ khó tìm implementation và số API công khai. Một lớp chỉ làm tăng vòng điều hướng mà không giảm coupling có thể là ứng viên Inline Class. Một lớp bảo vệ dữ liệu và chính sách có thể tiết kiệm chi phí sửa đổi dù thêm một file.

### Bước 6 — Thay đổi từng bước nếu quyết định xóa/gộp

Dùng **Move Method** hoặc **Inline Class** sau khi đã xác định đích nhận trách nhiệm. Giữ test và hợp đồng ổn định; chỉ xóa lớp khi caller đã được di chuyển và các bất biến vẫn có chủ sở hữu. Với API công khai hoặc dữ liệu lưu trữ, cần kế hoạch tương thích, không chỉ IDE Rename.

### Bước 7 — Đo lại sau thay đổi

Sau khi bỏ hoặc giữ lớp, việc thêm phiên bản hợp đồng, thay quy tắc vòng đời hay bổ sung đơn vị tiền mới có rõ và ít rủi ro hơn không? Số nơi phải sửa có giảm không? Các test còn diễn đạt được hợp đồng không? Mức gián tiếp có phù hợp không?

**Không cần thay đổi nếu bằng chứng chưa cho thấy cải thiện.** Giữ nguyên một lớp nhỏ đã có trách nhiệm rõ cũng là quyết định thiết kế có cơ sở.

## 14. Các chỉ số và bằng chứng nên dùng

| Tín hiệu | Cách đọc hữu ích | Giới hạn |
| --- | --- | --- |
| **Số dòng/phương thức** | Xác định ứng viên cần đọc. | Không đo giá trị bảo vệ hợp đồng. |
| **Số caller và vị trí sử dụng** | Biết phạm vi ảnh hưởng khi xóa lớp. | Nhiều caller có thể chỉ do cấu trúc hệ thống bình thường. |
| **Churn theo lý do thay đổi** | Lớp có thay đổi do hợp đồng khác với domain không? | Ít thay đổi không có nghĩa thừa: hợp đồng ổn định có thể rất quan trọng. |
| **Số nơi thực hiện cùng validation/mapping** | Đánh giá nguy cơ Duplicate Code và Shotgun Surgery nếu xóa lớp. | Nhiều phép kiểm tra có thể thuộc các chính sách khác nhau. |
| **Test hợp đồng độc lập** | Bằng chứng về bất biến, vòng đời hoặc chuyển đổi cần bảo vệ. | Test xanh không chứng minh phải dùng class thay vì module. |
| **Lỗi hồi quy do sai trạng thái/đơn vị** | Chỉ ra hậu quả thực tế của việc thiếu ranh giới. | Không có lỗi đã ghi nhận chưa có nghĩa rủi ro bằng không. |
| **Chi phí điều hướng/gián tiếp** | Reviewer có phải mở nhiều lớp chỉ để thấy một lời gọi? | Một bước gián tiếp có thể cần thiết cho port hoặc version. |
| **Số điểm sửa khi đổi hợp đồng** | Đo mức độ cách ly và khả năng bảo trì. | Thay đổi xuyên tầng hợp lệ vẫn có thể chạm nhiều file. |

Không gắn nhãn **Lazy Class** chỉ vì số phương thức thấp, và cũng không giữ lớp chỉ vì nó có coverage 100%. Thước đo có ích nhất là **trách nhiệm được bảo vệ và tác động khi thay đổi**.

## 15. Bài tập tự đánh giá

### Tình huống A — Lớp chuyển đổi trạng thái chỉ 12 dòng

Một lớp **PartnerV1StatusAdapter** đổi ba chuỗi V1 thành enum miền. Có hai phiên bản giao thức còn hoạt động. Reviewer đề nghị xóa vì lớp quá nhỏ.

**Câu hỏi:** Giữ lớp hay gộp vào handler?

**Hướng phân tích:** Có lý do giữ **ranh giới hợp đồng theo phiên bản**, đặc biệt nếu handler không nên biết cả V1/V2. Cần test mapping, mã lạ và phiên bản. Nếu không cần object instance, có thể dùng module hàm thuần mà vẫn giữ ranh giới, nhưng không nên để wire code lan vào miền chỉ vì class ít dòng.

### Tình huống B — Lớp chỉ có hai thao tác, nhưng là state machine

**RefundReview** có **approve** và **reject**, không cho chuyển sau khi đã kết thúc. Một người muốn thay bằng trường status string trên DTO để giảm file.

**Hướng phân tích:** Cần giữ nơi bảo vệ bất biến chuyển tiếp; lớp nhỏ có giá trị ở **vòng đời**. Có thể chọn state machine thuần tương đương, nhưng không được để mọi caller gán status tùy ý. Với dữ liệu bền vững, thêm kiểm soát concurrency ở repository.

### Tình huống C — Lớp giữ một number

**NonNegativeVnd** chỉ có factory và add; nhiều luồng đang dùng để kiểm tra phí VND. Người review muốn truyền number cho “đơn giản”.

**Hướng phân tích:** Hãy đếm số caller phải tự kiểm tra số nguyên an toàn, âm và đơn vị. Nếu class bảo vệ bất biến tại nhiều ranh giới, nó có giá trị ngữ nghĩa. Nếu chỉ dùng một lần trong hàm nhỏ, có thể cân nhắc hàm/factory hoặc biến có tên phù hợp.

### Tình huống D — Delegate một dòng không thêm gì

**OrderActionForwarder.confirm(id)** chỉ gọi **OrderService.confirm(id)**, có một caller nội bộ và không có yêu cầu hợp đồng riêng.

**Hướng phân tích:** Đây là ứng viên Remove Middle Man/Inline Class. Trước khi xóa, xác nhận không có caller ngoài, không có nghĩa vụ auth, mapping, logging, transaction hoặc khả năng thay implementation có ích.

### Tình huống E — Giữ class bằng cách thêm trách nhiệm không liên quan

Để một value object không bị gọi là Lazy Class, nhóm thêm **saveToDatabase**, **toLocalizedHtml** và **sendEmail** vào nó.

**Hướng phân tích:** Thêm phương thức làm lớp dài hơn nhưng không tăng tính kết dính. Nên giữ bất biến và hành vi nội tại ở value object, còn persistence, định dạng UI và thông báo ở các thành phần có trách nhiệm tương ứng.

### Tình huống F — Test xanh nhưng vẫn có rủi ro

Unit test RefundReview xanh, nhưng hai worker cùng nạp trạng thái PENDING và ghi quyết định trái ngược xuống DB.

**Hướng phân tích:** Lớp chỉ bảo vệ vòng đời **trong một instance**. Cần hợp đồng ghi bền vững có điều kiện, version/transaction phù hợp và integration test cạnh tranh. Không vì vậy mà xóa class; cũng không vì có class mà bỏ qua nhất quán giữa tiến trình.

## 16. Checklist quyết định cho code review

- **Hợp đồng:** lớp có cách ly API, dữ liệu wire, phiên bản, lỗi hoặc điểm mở rộng thật không?
- **Vòng đời:** có bất biến chuyển trạng thái, tài nguyên hoặc quy tắc đóng/mở mà caller không được tự phá không?
- **Ngữ nghĩa:** có đơn vị, giá trị hợp lệ hoặc thao tác có nghĩa cần được bảo vệ không?
- **Trách nhiệm:** hành vi thuộc đúng khái niệm của lớp, hay lớp đang mang I/O/chính sách không liên quan?
- **Bằng chứng:** có yêu cầu, test, lỗi hoặc thay đổi lịch sử chứng minh giá trị ranh giới không?
- **Lựa chọn thay thế:** một module/hàm thuần, value object hoặc wrapper nhỏ khác có giữ được hợp đồng với ít gián tiếp hơn không?
- **Tương thích:** xóa/gộp class có làm đổi API, dữ liệu serialize, ngoại lệ hoặc hành vi caller ngoài không?
- **Kiểm thử:** test của hợp đồng, vòng đời, bất biến và những đường tích hợp quan trọng có còn phù hợp sau sửa không?
- **Kết quả bảo trì:** thay đổi tương lai có ít điểm sửa, ít coupling và dễ kiểm tra hơn không?

Một nhận xét review tốt có thể viết:

> **Lớp:** PartnerDeliveryStatusV1Adapter, hai phương thức chuyển đổi.  
> **Bằng chứng:** V1 và mô hình miền dùng bộ trạng thái khác nhau; nhiều caller cần cùng phép dịch, V2 có thể thay mã wire.  
> **Hợp đồng được bảo vệ:** mã lạ bị từ chối; không rò tên trạng thái V1 vào domain.  
> **Quyết định:** giữ ranh giới chuyển đổi và test hợp đồng. Giữ class nếu phù hợp cơ chế injection; nếu không, có thể chuyển thành module hàm thuần.  
> **Không làm:** gộp mapping vào domain hoặc xóa chỉ vì lớp ít dòng.

Nếu một lớp chỉ có một lời gọi chuyển tiếp và không có lý do độc lập, nhận xét cũng nên ghi rõ bằng chứng rằng **caller có thể đi trực tiếp** và các hợp đồng vẫn được bảo vệ sau Inline Class.

## Kết luận

Một lớp nhỏ không phải **cấu trúc ít giá trị** chỉ vì nó có ít dòng code. Nó đáng giữ khi giúp hệ thống bảo vệ **hợp đồng** với bên ngoài hoặc giữa các tầng, kiểm soát **vòng đời và chuyển trạng thái**, hoặc diễn đạt **ngữ nghĩa và bất biến** mà string/number thô dễ làm mất. Nhưng lớp nhỏ không tự động có giá trị: wrapper chuyển tiếp vô nghĩa, object không có trách nhiệm và abstraction dựng cho khả năng chưa có bằng chứng vẫn có thể là Lazy Class hoặc Middle Man.

Hãy thử mô phỏng việc xóa lớp, xem ai phải gánh lại validation, mapping và kiểm soát trạng thái; kiểm chứng bằng test, lịch sử thay đổi và số nơi chịu ảnh hưởng. **Giữ lớp nhỏ khi nó bảo vệ một điều thực sự quan trọng; xóa hoặc thay hình thức khi cùng trách nhiệm có thể được thể hiện rõ hơn, an toàn hơn và ít gián tiếp hơn.**
