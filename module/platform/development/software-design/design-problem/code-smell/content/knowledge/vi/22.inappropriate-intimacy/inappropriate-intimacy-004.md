# Thu hẹp giao diện và chuyển trách nhiệm về chủ sở hữu

Khi một lớp phải biết cấu trúc dữ liệu bên trong, thứ tự cập nhật field và những bất biến thuộc lớp khác để hoàn thành công việc, hai lớp đang có mức độ gắn bó đáng nghi ngờ. Một chỉnh sửa nhỏ trong lớp chứa dữ liệu có thể buộc nhiều nơi khác thay đổi theo. Đây là dấu hiệu thường được gọi là **Inappropriate Intimacy** (*phụ thuộc quá sâu vào chi tiết nội bộ*).

Giải pháp không đơn giản là thêm nhiều getter hoặc đổi tất cả field thành **private**. Nếu một service vẫn lấy hàng loạt giá trị qua getter, tự quyết định thay đổi rồi gọi các setter theo đúng thứ tự, **trách nhiệm và hiểu biết về bất biến vẫn nằm sai chỗ**. Hai hướng đáng cân nhắc là **thu hẹp giao diện mà một consumer cần biết** và **chuyển hành vi về thành phần thật sự sở hữu dữ liệu hoặc quy tắc đó**.

Bài học thuộc chương **Phụ thuộc chi tiết nội bộ** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là học nhận diện code smell, xác minh bằng ngữ cảnh, test và bằng chứng thay đổi, rồi chọn refactoring thích hợp thay vì sửa máy móc. Ta sẽ liên hệ với **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**; đồng thời phân biệt quan hệ cộng tác hợp lệ với sự thân mật quá mức giữa các lớp.

## 1. Inappropriate Intimacy là gì?

Hai thành phần có thể cộng tác với nhau qua một hợp đồng rõ ràng. Sự cộng tác trở nên có vấn đề khi **một thành phần phải hiểu và điều khiển cách thành phần khác được tổ chức bên trong**.

Một ví dụ phác thảo:

~~~ts
function reserveCampaignQuota(
  quota: CampaignQuota,
  count: number
): void {
  const remaining =
    quota.getLimit() - quota.getAllocated();

  if (count > remaining) {
    throw new Error("QUOTA_EXCEEDED");
  }

  quota.setAllocated(quota.getAllocated() + count);
}
~~~

Hàm này không chỉ yêu cầu quota thực hiện hành động **phân bổ**. Nó biết quota lưu **limit**, **allocated**, công thức **remaining**, và phải gọi **setAllocated** theo điều kiện nào. Nếu một ngày quota chuyển sang nhiều nhóm phân bổ hoặc thêm quy tắc giữ hạn mức, caller có thể phải sửa vì đã sao chép kiến thức thuộc về quota.

Một giao diện giàu ngữ nghĩa hơn có thể là:

~~~ts
quota.allocate(count);
~~~

Tên method diễn đạt **ý định nghiệp vụ**, còn phép kiểm tra và cập nhật nằm ở nơi sở hữu bất biến. Tuy nhiên, việc chuyển hành vi chỉ đúng nếu **CampaignQuota** thật sự là chủ sở hữu chính sách phân bổ. Nếu hạn mức phụ thuộc vào một dịch vụ phê duyệt bên ngoài, ta cần phân chia trách nhiệm thay vì dồn I/O và mọi quy tắc vào entity.

### 1.1. Các dấu hiệu thường thấy

- Một class đọc hoặc sửa nhiều field của class khác, nhất là các field có quan hệ bất biến.
- Caller phải biết **gọi setter A trước setter B** để giữ trạng thái hợp lệ.
- Nhiều nơi tự lặp lại cùng phép tính dựa trên getter của một object.
- Method **service.getCustomer().getAccount().getSettings().getFlag()** khiến consumer biết sâu về cấu trúc thành phần khác.
- Hai class gọi qua lại, import lẫn nhau hoặc dựa vào các method **internal/protected** vốn không dành cho consumer.
- Một thay đổi cách lưu dữ liệu bắt nhiều module cập nhật, dù hành vi nghiệp vụ không đổi.
- Lớp cung cấp rất nhiều getter/setter nhưng không có thao tác nào theo ngôn ngữ miền.
- Một method chỉ liên tục đọc dữ liệu thuộc đối tượng khác — có thể đồng thời là **Feature Envy**.

Đây là **tín hiệu để đặt giả thuyết**, chưa phải kết luận phải dùng **Move Method** ngay.

## 2. Phân biệt chi tiết nội bộ với hợp đồng công khai có chủ đích

Không phải mọi truy cập sâu đều sai. Một báo cáo cần đọc dữ liệu để hiển thị; một serializer phải hiểu schema; một adapter phải biết định dạng request của đối tác; một ORM có thể cần cơ chế mapping nhất định.

| Tình huống | Dấu hiệu đáng ngờ | Khi có thể là hợp đồng hợp lý |
| --- | --- | --- |
| Service đọc nhiều getter rồi sửa nhiều setter của entity | Service đang điều khiển bất biến thuộc entity | Một application service điều phối nhiều aggregate và transaction thật sự cần thiết |
| Controller đọc nhiều tầng object để quyết định quyền | Có thể bỏ qua domain rule hoặc authorization boundary | Read model/DTO được thiết kế riêng cho trình bày, không thể ghi ngược |
| Adapter biết chi tiết JSON của nhà cung cấp | Chi tiết giao thức lan sang domain | Chính adapter là nơi *phải* biết schema ngoài và bảo vệ phiên bản |
| Một object expose collection mutable | Caller có thể sửa state ngoài đường kiểm soát | Đó thật sự là builder hoặc cấu trúc sở hữu chung có API được công bố |
| Hai class gọi qua lại | Coupling vòng hoặc vòng đời khó dự đoán | Collaboration hai chiều được thiết kế rõ, chẳng hạn một giao thức callback có hợp đồng |
| Consumer dùng API nhiều method | Interface có thể quá rộng, test phải mock những thứ không cần | Consumer thật sự cần tất cả method vì cùng một trách nhiệm |

**Mục tiêu không phải xóa mọi dependency**, mà là giữ dependency ở **đúng cấp độ trừu tượng** và **đúng ranh giới quyền sở hữu**.

### 2.1. Độ sâu truy cập không phải quy tắc tuyệt đối

~~~ts
const city = order.shippingAddress.city;
~~~

Nếu **shippingAddress** là DTO bất biến cho mục đích đọc, thao tác này có thể hoàn toàn rõ ràng. Ngược lại:

~~~ts
order.payment.internalLedger.pendingEntries.push(entry);
~~~

đáng nghi ngờ hơn vì caller có thể sửa một collection nội bộ và phá bất biến của ledger. **Law of Demeter** là gợi ý để giảm hiểu biết về cấu trúc cộng tác, không phải luật bắt buộc thay mọi chuỗi dấu chấm bằng wrapper.

## 3. “Ai sở hữu?” quan trọng hơn “Ai đang viết code?”

Chuyển trách nhiệm về chủ sở hữu nghĩa là tìm **nơi có đủ thông tin và quyền quyết định** để bảo vệ hành vi.

### 3.1. Chủ sở hữu dữ liệu và bất biến

Giả sử quota có bất biến:

~~~text
limit      = tổng số đơn vị được phép phân bổ
allocated  = số đơn vị đã phân bổ
remaining  = limit - allocated

0 <= allocated <= limit
~~~

Đối tượng giữ **limit** và **allocated** thường là nơi phù hợp để thực hiện **allocate(count)**, bởi nó có thể kiểm tra điều kiện và cập nhật các field liên quan như một hành động thống nhất.

Một service gọi **getLimit()**, **getAllocated()** và **setAllocated()** phải tự nhớ công thức và thứ tự cập nhật. Càng nhiều caller làm thế, thay đổi chính sách càng dễ gây **Duplicate Code** và **Shotgun Surgery**.

### 3.2. Chủ sở hữu quy tắc ngoại vi

Giả sử phân bổ quota còn phải gọi một dịch vụ thanh toán hoặc xác minh hợp đồng:

~~~text
Application Service
       |
       +----> External approval / policy
       |
       +----> CampaignQuota.allocate(count)
~~~

Quy tắc xác nhận từ dịch vụ ngoài **không tự động thuộc CampaignQuota**. Application service có thể điều phối I/O, transaction hoặc authorization; entity chỉ thực thi biến đổi nội tại đã được cho phép. Nếu cần bảo vệ tính nguyên tử giữa các hệ thống, bài toán còn liên quan transaction, idempotency và cơ chế bù trừ, không thể giải quyết chỉ bằng **Move Method**.

### 3.3. Chủ sở hữu định dạng giao tiếp

Tên khóa JSON, mã lỗi của đối tác và cách ký request thường thuộc **adapter**. Nếu đưa chúng vào entity vì entity “sở hữu order”, domain sẽ phụ thuộc vào phiên bản giao thức. **Move Method** đúng nghĩa phải giảm coupling, không chuyển coupling sang nơi khác.

## 4. Phương pháp xác minh phụ thuộc quá sâu

Trước khi chọn kỹ thuật, lập **bản đồ tương tác** giữa consumer và thành phần nó đang sử dụng:

~~~text
                  QuotaAllocationService
                    /       |       \
                   v        v        v
             getLimit   getAllocated  setAllocated
                    \       |       /
                     v      v      v
                      CampaignQuota

        Service biết công thức, thứ tự và bất biến.

Sau khi chuyển trách nhiệm:

                  QuotaAllocationService
                           |
                           v
                    allocate(count)
                           |
                           v
                      CampaignQuota
                  (tự bảo vệ bất biến)
~~~

Để kiểm chứng, ghi rõ:

| Câu hỏi | Dấu hiệu thu thập | Kết luận có thể rút ra |
| --- | --- | --- |
| **Ai thay đổi khi yêu cầu đổi?** | Lịch sử commit, issue, bug fix | Nếu thay quota rule luôn sửa service, có thể responsibility nằm sai nơi |
| **Ai đọc/ghi cùng một field?** | Find References, các setter, mutation site | Nhiều đường ghi làm bất biến khó bảo vệ |
| **Caller biết điều gì về storage?** | Chuỗi getter, index, enum nội bộ, flag | Có thể đang phụ thuộc cấu trúc thay vì hành vi |
| **Chức năng nào thuộc miền dữ liệu?** | Đặc tả nghiệp vụ, tên method và owner | Có cơ sở để chuyển method/field |
| **Có caller ngoài repository không?** | SDK, plugin, reflection, cấu hình, version | Có thể phải giữ facade hoặc API cũ |
| **Có I/O, side effect, concurrency không?** | Call graph, transaction, audit, event | Di chuyển code có thể đổi thời điểm hoặc phạm vi hiệu lực |
| **Bước sửa có giảm hiểu biết không?** | Số method mà consumer cần gọi và mock | Narrow interface có thể giúp nếu thực sự thu hẹp dependency |

Một bảng đếm getter hay độ dài chuỗi dấu chấm chỉ là **tín hiệu**. Nếu một báo cáo có nhu cầu đọc 20 cột qua DTO công khai, nó không tự trở thành sai thiết kế vì đọc nhiều field.

## 5. Ví dụ xuyên suốt: service can thiệp sâu vào CampaignQuota

Ta dùng TypeScript và một quota chiến dịch đơn giản để minh họa. **CampaignQuota** lưu giới hạn và số lượng đã phân bổ; **QuotaAllocationService** là facade công khai cho caller. Mục tiêu của bước refactoring là để **CampaignQuota** sở hữu hành động phân bổ, trong khi facade vẫn giữ API đã công bố.

### 5.1. Hợp đồng hiện có cần bảo toàn

Các điều kiện sau là **đặc tả giả định của ví dụ**, không phải chính sách quota chung của mọi hệ thống:

1. **new CampaignQuota(limit, allocated = 0)** nhận hai số nguyên an toàn. **limit** phải không âm; **allocated** phải trong **[0, limit]**.
2. Giới hạn không hợp lệ ném **RangeError("INVALID_LIMIT")**; giá trị đã phân bổ không hợp lệ ném **RangeError("INVALID_ALLOCATED")**.
3. Hai getter **getLimit()**, **getAllocated()** trả số hiện tại, không có side effect.
4. **setAllocated(next)** là API public cũ: kiểm tra **next** và gán lượng đã phân bổ hợp lệ. Chưa được phép xóa hoặc đổi hợp đồng setter trong bước này.
5. **QuotaAllocationService.allocate(quota, count)** nhận **count** là số nguyên an toàn **dương**, nếu không hợp lệ ném **RangeError("INVALID_COUNT")**.
6. Nếu **count > limit - allocated**, phương thức ném **Error("QUOTA_EXCEEDED")** trước khi cập nhật. Nếu đủ, cộng **count** vào **allocated** và trả lượng mới.
7. Khi ném lỗi, trạng thái quota không đổi. API đồng bộ, không I/O, không callback, không phát event hoặc audit.
8. Quota không được chia sẻ giữa các tác vụ đồng thời đang cập nhật; phần này mô tả một phép cập nhật **trong bộ nhớ, tuần tự**, không hứa tính nguyên tử ở database hoặc nhiều process.
9. Consumer có thể đang dùng constructor, getters, setter và **QuotaAllocationService.allocate**; ta cần giữ tên, kiểu tham số, kết quả và exception ở các API ấy.

Với yêu cầu thật, các điều kiện phải lấy từ contract, test và người sở hữu nghiệp vụ. Không được âm thầm đổi quy tắc số lượng, lỗi hoặc API vì refactoring trông hợp lý.

### 5.2. Trước: service biết các field và cách giữ bất biến

~~~ts
// campaign-quota.ts — phiên bản trước
export class CampaignQuota {
  private readonly limit: number;
  private allocated: number;

  constructor(limit: number, allocated = 0) {
    if (!Number.isSafeInteger(limit) || limit < 0) {
      throw new RangeError("INVALID_LIMIT");
    }
    if (
      !Number.isSafeInteger(allocated) ||
      allocated < 0 ||
      allocated > limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.limit = limit;
    this.allocated = allocated;
  }

  getLimit(): number {
    return this.limit;
  }

  getAllocated(): number {
    return this.allocated;
  }

  setAllocated(next: number): void {
    if (
      !Number.isSafeInteger(next) ||
      next < 0 ||
      next > this.limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.allocated = next;
  }
}

// quota-allocation-service.ts
import { CampaignQuota } from "./campaign-quota";

export class QuotaAllocationService {
  allocate(quota: CampaignQuota, count: number): number {
    if (!Number.isSafeInteger(count) || count <= 0) {
      throw new RangeError("INVALID_COUNT");
    }

    const remaining = quota.getLimit() - quota.getAllocated();
    if (count > remaining) {
      throw new Error("QUOTA_EXCEEDED");
    }

    const next = quota.getAllocated() + count;
    quota.setAllocated(next);
    return next;
  }
}
~~~

**CampaignQuota** đã bảo vệ miền hợp lệ của setter. Tuy nhiên, **QuotaAllocationService** vẫn biết công thức **remaining**, trình tự kiểm tra–cập nhật và cách phối hợp getter/setter. Service đang sở hữu phần lớn hành vi **allocate** dù không sở hữu **allocated**.

Đây là **Inappropriate Intimacy** đáng cân nhắc vì service cần hiểu quá nhiều chi tiết của quota, đồng thời một người khác có thể sao chép công thức phân bổ sang batch job hoặc controller.

Nếu service có nhiệm vụ điều phối approval, ghi sự kiện hoặc transaction, ta vẫn có thể giữ service. Điều cần chuyển là **phép cập nhật bất biến thuộc quota**, không phải mọi trách nhiệm của service.

### 5.3. Sau: chuyển hành vi vào chủ sở hữu

Phiên bản sau là **phương án thay thế hoàn chỉnh**, giữ toàn bộ API cũ của **CampaignQuota** và **QuotaAllocationService**, đồng thời bổ sung method nghiệp vụ **allocate(count)**:

~~~ts
// campaign-quota.ts — phiên bản sau
export class CampaignQuota {
  private readonly limit: number;
  private allocated: number;

  constructor(limit: number, allocated = 0) {
    if (!Number.isSafeInteger(limit) || limit < 0) {
      throw new RangeError("INVALID_LIMIT");
    }
    if (
      !Number.isSafeInteger(allocated) ||
      allocated < 0 ||
      allocated > limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.limit = limit;
    this.allocated = allocated;
  }

  getLimit(): number {
    return this.limit;
  }

  getAllocated(): number {
    return this.allocated;
  }

  // Giữ setter cũ vì còn consumer công khai.
  // Điều kiện loại bỏ phải được xử lý bằng migration/versioning riêng.
  setAllocated(next: number): void {
    if (
      !Number.isSafeInteger(next) ||
      next < 0 ||
      next > this.limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.allocated = next;
  }

  allocate(count: number): number {
    if (!Number.isSafeInteger(count) || count <= 0) {
      throw new RangeError("INVALID_COUNT");
    }

    const remaining = this.limit - this.allocated;
    if (count > remaining) {
      throw new Error("QUOTA_EXCEEDED");
    }

    const next = this.allocated + count;
    this.setAllocated(next);
    return next;
  }
}

// quota-allocation-service.ts
import { CampaignQuota } from "./campaign-quota";

export class QuotaAllocationService {
  allocate(quota: CampaignQuota, count: number): number {
    return quota.allocate(count);
  }
}
~~~

**Thay đổi nội bộ:** service chỉ còn gửi thông điệp **“hãy phân bổ count”**. Quota sở hữu công thức, điều kiện lỗi và cập nhật state. Nếu sau này quota có thêm quy tắc nội tại, sửa tại cùng nơi sở hữu dữ liệu thay vì mỗi caller phải biết cách phối hợp nhiều getter/setter.

**Hợp đồng giữ lại:** constructor, các getter, setter cũ, chữ ký **QuotaAllocationService.allocate**, giá trị trả về, kiểu lỗi và thời điểm cập nhật. Phép **setAllocated(next)** vẫn giữ validation giống trước; với dữ liệu của ví dụ, service không thêm I/O hay side effect.

**Giới hạn quan trọng:** public setter cũ vẫn cho consumer thay đổi trạng thái một cách chủ động. Sau bước này **service đã giảm sự phụ thuộc**, nhưng toàn bộ giao diện **CampaignQuota chưa thật sự được thu hẹp ở cấp API công khai**. Không được tuyên bố mọi đường ghi đã được đóng gói hoàn toàn khi setter cũ vẫn tồn tại. Thu hẹp public API là bước tiếp theo có quản lý tương thích, không thuộc refactoring bảo toàn hợp đồng này.

### 5.4. Vì sao không xóa setter trong cùng bước?

Một consumer bên ngoài có thể đang gọi:

~~~ts
const quota = new CampaignQuota(100, 20);
quota.setAllocated(25);
console.log(quota.getAllocated()); // 25
~~~

Nếu tự xóa **setAllocated** hoặc khiến nó chỉ được gọi từ nội bộ, caller này có thể không biên dịch hoặc lỗi runtime. Nếu đổi setter từ “gán giá trị tuyệt đối” sang “cộng thêm” mà giữ tên, hành vi còn sai nguy hiểm hơn.

**Chiến lược chuyển đổi theo giai đoạn:**

1. Chuyển những nơi đang thực hiện hành động phân bổ sang **quota.allocate(count)**.
2. Theo dõi hoặc kiểm kê nơi còn gọi **setAllocated**; xác nhận đó là thao tác nhập/migration hay chỉ là code cũ.
3. Nếu cần, bổ sung các phương thức có ý nghĩa khác như **resetFromSnapshot** cho cơ chế restore, với hợp đồng rõ.
4. Đánh dấu setter cũ là **deprecated** theo quy trình dự án; giữ hành vi trong các phiên bản vẫn hỗ trợ.
5. Chỉ xóa hoặc thu hẹp nó khi phạm vi consumer và chính sách versioning cho phép. Đó là **thay đổi API có chủ đích**, không phải hành động dọn mã vô điều kiện.

Đôi khi setter công khai được duy trì vô thời hạn vì yêu cầu serialization hoặc một SDK đã cam kết. Khi ấy có thể giới hạn **cách code mới phụ thuộc vào nó** mà không thể ngay lập tức thu hẹp toàn bộ bề mặt public.

## 6. Kiểm thử hợp đồng trước và sau

Ví dụ Vitest dưới đây kiểm tra hành vi public, có thể chạy cho **hai phiên bản thay thế nhau**. Bộ test không giả định method mới **CampaignQuota.allocate** đã tồn tại ở phiên bản trước; nó kiểm tra qua **QuotaAllocationService** và các API cũ.

~~~ts
import { describe, expect, it } from "vitest";
import { CampaignQuota } from "./campaign-quota";
import { QuotaAllocationService } from "./quota-allocation-service";

describe("quota allocation public contract", () => {
  it("phân bổ thành công và trả lượng mới", () => {
    const quota = new CampaignQuota(10);
    const service = new QuotaAllocationService();

    expect(service.allocate(quota, 3)).toBe(3);
    expect(service.allocate(quota, 4)).toBe(7);
    expect(quota.getLimit()).toBe(10);
    expect(quota.getAllocated()).toBe(7);
  });

  it("cho phép sử dụng đúng phần quota còn lại", () => {
    const quota = new CampaignQuota(5, 2);
    const service = new QuotaAllocationService();

    expect(service.allocate(quota, 3)).toBe(5);
    expect(quota.getAllocated()).toBe(5);

    expect(() => service.allocate(quota, 1))
      .toThrow(new Error("QUOTA_EXCEEDED"));
    expect(quota.getAllocated()).toBe(5);
  });

  it("giữ nguyên trạng thái khi count không hợp lệ", () => {
    const quota = new CampaignQuota(8, 3);
    const service = new QuotaAllocationService();

    for (const count of [0, -1, 1.5, Number.NaN]) {
      expect(() => service.allocate(quota, count))
        .toThrow(new RangeError("INVALID_COUNT"));
      expect(quota.getAllocated()).toBe(3);
    }
  });

  it("không cập nhật quota nếu yêu cầu vượt phần còn", () => {
    const quota = new CampaignQuota(7, 6);
    const service = new QuotaAllocationService();

    expect(() => service.allocate(quota, 2))
      .toThrow("QUOTA_EXCEEDED");
    expect(quota.getAllocated()).toBe(6);
    expect(quota.getLimit()).toBe(7);
  });

  it("giữ validation của constructor", () => {
    expect(() => new CampaignQuota(-1))
      .toThrow(new RangeError("INVALID_LIMIT"));
    expect(() => new CampaignQuota(5, 6))
      .toThrow(new RangeError("INVALID_ALLOCATED"));
    expect(() => new CampaignQuota(2.5))
      .toThrow(new RangeError("INVALID_LIMIT"));
  });

  it("vẫn giữ setter public cho caller cũ", () => {
    const quota = new CampaignQuota(10, 2);

    quota.setAllocated(8);
    expect(quota.getAllocated()).toBe(8);
    expect(() => quota.setAllocated(11))
      .toThrow(new RangeError("INVALID_ALLOCATED"));
    expect(quota.getAllocated()).toBe(8);
  });

  it("không trộn trạng thái giữa hai quota khác nhau", () => {
    const first = new CampaignQuota(4);
    const second = new CampaignQuota(9);
    const service = new QuotaAllocationService();

    expect(service.allocate(first, 4)).toBe(4);
    expect(service.allocate(second, 2)).toBe(2);
    expect(first.getAllocated()).toBe(4);
    expect(second.getAllocated()).toBe(2);
  });
});
~~~

**Test này bảo vệ điều gì?** Không chỉ kết quả cuối mà cả trạng thái sau lỗi, biên **count == remaining**, validation và hợp đồng của setter cũ. Nếu bản refactor đổi thứ tự validate hoặc sai phép cộng, một số trường hợp có khả năng phát hiện sai khác.

**Test không chứng minh mọi điều:** không kiểm tra reflection hoặc consumer của SDK bên ngoài; không mô phỏng các luồng cập nhật song song; không bảo đảm transaction ở database. Đối với hệ thống thật, cần bổ sung test tích hợp và bằng chứng consumer phù hợp. Các khối mã là ví dụ học thuật; bài không khẳng định đã thực thi chúng trên một dự án.

## 7. Thu hẹp giao diện mà consumer nhìn thấy

**Interface Segregation** khuyến khích consumer chỉ phụ thuộc vào những khả năng nó thật sự cần. Một class có thể cung cấp nhiều hành vi cho các consumer khác nhau, nhưng mỗi consumer không cần biết mọi method.

### 7.1. Phụ thuộc vào một interface quá rộng

~~~ts
interface CustomerDirectory {
  findById(id: string): Readonly<{
    id: string;
    email: string;
    creditLimitVnd: number;
  }> | null;

  updateCreditLimit(id: string, amountVnd: number): void;
  listAllCustomerIds(): string[];
}

class ReceiptAddressService {
  constructor(private readonly directory: CustomerDirectory) {}

  emailOf(customerId: string): string | null {
    return this.directory.findById(customerId)?.email ?? null;
  }
}
~~~

**ReceiptAddressService** chỉ cần **findById**, nhưng constructor yêu cầu một object còn có **updateCreditLimit** và **listAllCustomerIds**. Điều này không tự gây bug, song khiến fake trong test phải mô phỏng những khả năng không liên quan và tăng coupling ở cấp kiểu.

### 7.2. Thu hẹp yêu cầu của consumer

Với đúng các kiểu đã khai báo ở ví dụ trên:

~~~ts
type CustomerLookup = Pick<CustomerDirectory, "findById">;

class ReceiptAddressService {
  constructor(private readonly directory: CustomerLookup) {}

  emailOf(customerId: string): string | null {
    return this.directory.findById(customerId)?.email ?? null;
  }
}
~~~

Lớp nhận ít yêu cầu hơn nhưng **không đổi hành vi**. Consumer từng truyền một **CustomerDirectory** đầy đủ vẫn thỏa interface hẹp theo **structural typing** của TypeScript. Một fake test chỉ cần method **findById**. Với ngôn ngữ có nominal typing, ABI hoặc dynamic proxy, đổi kiểu interface có thể là thay đổi tương thích; không tự suy trường hợp TypeScript là quy tắc chung.

**Giới hạn:** hàm **findById** vẫn trả một record có nhiều field. Nếu nhu cầu chỉ là địa chỉ email và số caller lớn, có thể cân nhắc một query rõ hơn như **emailOf(customerId)** trong adapter/repository. Nhưng việc tạo query mới phải được xác minh lợi ích; không cần một lớp/adapter cho từng property chỉ để tối thiểu hóa số trường.

### 7.3. Giao diện hẹp không nhất thiết là interface mới

Trong TypeScript, có thể dùng một kiểu cấu trúc nhỏ:

~~~ts
type EmailLookup = {
  findById(id: string): { email: string } | null;
};
~~~

Khi hợp đồng chỉ cần một hành vi, tên kiểu rõ có thể đủ. Đừng tạo một cây **AbstractDirectoryProviderFactory** chỉ để giảm ba method còn một: đó có thể là **Premature Generalization**. Mục tiêu là giảm tri thức và trách nhiệm, không tăng số abstraction để đạt một tiêu chí hình thức.

## 8. Tránh “getter/setter hóa” mọi bất biến

Một phản ứng đối với field public là thêm getter và setter:

~~~ts
class Account {
  private balanceVnd = 0;

  getBalanceVnd(): number {
    return this.balanceVnd;
  }

  setBalanceVnd(next: number): void {
    this.balanceVnd = next;
  }
}
~~~

Đây là **đóng gói về mặt cú pháp**, chưa chắc đóng gói ý định. Nếu mọi consumer vẫn có quyền đặt **balanceVnd** bằng bất cứ giá trị nào, họ tiếp tục chịu trách nhiệm giữ bất biến của account.

Một giao diện nghiệp vụ có thể cần:

~~~ts
account.deposit(amountVnd);
account.withdraw(amountVnd);
~~~

Nhưng đây chỉ là **đề xuất mô hình**, không phải hai method có thể tự thay thế setter trong mọi hệ thống. Số dư thực có thể thuộc ledger bất biến hoặc hệ thống đối soát; nếu chuyển toàn bộ nghiệp vụ giao dịch vào entity mà bỏ transaction, audit hoặc idempotency, thiết kế có thể kém đúng hơn.

Điểm cần xem là **ai có thẩm quyền thay đổi trạng thái**, **bất biến được kiểm tra ở đâu**, và **có đường cập nhật vượt qua cơ chế bảo vệ không**.

### 8.1. Encapsulate Collection

~~~ts
class Cart {
  readonly items: Array<{ sku: string; quantity: number }> = [];
}

const cart = new Cart();
cart.items.push({ sku: "A", quantity: -10 });
~~~

**readonly items** chỉ cấm thay reference của property ở cấp TypeScript; mảng vẫn mutable. Nếu quantity phải dương, caller vừa có thể phá invariant của cart.

Có thể chuyển sang API có chủ sở hữu:

~~~ts
class Cart {
  private readonly items: Array<{ sku: string; quantity: number }> = [];

  addItem(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }
    this.items.push({ sku, quantity });
  }

  listItems(): ReadonlyArray<Readonly<{ sku: string; quantity: number }>> {
    return this.items.map(item => ({ ...item }));
  }
}
~~~

Ở đây **listItems** trả snapshot mới ở cả cấp mảng và phần tử phẳng; không đưa mảng mutable nội bộ cho caller sửa. Nếu dữ liệu lồng nhau, phép sao chép nông không đủ. Và nếu **items** là API public đã được phát hành, đổi nó thành private **có thể phá tương thích**; cần kế hoạch migration riêng, không ngụy trang thành refactoring bảo toàn hợp đồng.

## 9. Chọn Move Method, Hide Delegate hay tách lớp?

Không có một phép tái cấu trúc đúng cho mọi kiểu quan hệ thân mật quá mức.

| Dấu hiệu đã xác minh | Kỹ thuật có thể cân nhắc | Điều cần bảo vệ |
| --- | --- | --- |
| Method chủ yếu dùng dữ liệu và bất biến của đối tượng khác | **Move Method** về nơi sở hữu quy tắc | Public API, semantics, side effect, dependency |
| Consumer biết sâu chuỗi cộng tác **A → B → C** | **Hide Delegate** hoặc query có ngữ nghĩa tại boundary | Không biến object gốc thành “God Facade” chứa mọi lời gọi |
| Caller sửa trực tiếp field hoặc collection thuộc owner | **Encapsulate Field/Collection** và hành vi cập nhật có chủ đích | Khả năng tương thích của các consumer đang ghi trực tiếp |
| Interface bắt consumer biết quá nhiều method | **Extract Interface**, **Pick** hoặc type nhỏ ở phía consumer | Các caller cũ và cấu hình DI |
| Hai class trao đổi nhiều field để hoàn thành một thao tác | **Move Method**, xem lại nhóm bất biến, đôi khi **Extract Class** | Không chia tách một invariant cần cập nhật nguyên tử |
| Hai module có dependency vòng | Thay đổi hướng phụ thuộc, hợp đồng port/adapter | Initialization, lifecycle và error paths |
| Quy tắc cần I/O ngoài aggregate | Giữ application service điều phối, chuyển phần thuần về owner | Transaction, authorization, audit, idempotency |

### 9.1. Move Method không phải “method nào đọc nhiều field thì chuyển”

Một **ReportBuilder** đọc 20 field từ DTO của đơn hàng để xuất báo cáo có thể đúng trách nhiệm của nó. Chuyển toàn bộ logic báo cáo vào **Order** chỉ vì nó đọc nhiều field sẽ làm Order biết về định dạng PDF, ngôn ngữ hiển thị và thư viện report.

Ngược lại, một method thực hiện **reserveUnits** bằng cách đọc/ghi **stock.onHand** và **stock.reserved** rồi kiểm tra bất biến kho có nhiều lý do để chuyển về **Stock**. Hãy xem **nguyên nhân thay đổi** và **ai có quyền bảo vệ quy tắc** chứ không chỉ đếm số getter.

### 9.2. Hide Delegate cần đặt ở biên có ý nghĩa

Nếu một caller nhiều lần truy cập:

~~~ts
order.customer.account.billingAddress.postalCode
~~~

thì một query như **order.billingPostalCode()** có thể giảm coupling với cấu trúc lồng nhau **khi truy vấn đó là hợp đồng hợp lý của Order**. Nhưng nếu cứ thêm method chuyển tiếp cho mọi field của Customer, Order có nguy cơ thành một facade khổng lồ chỉ làm việc ủy quyền. Có thể tách một **BillingDetails** read model phù hợp cho consumer thay vì tiếp tục mở rộng API của Order.

### 9.3. Đừng tạo vòng phụ thuộc mới

~~~text
Trước:  CheckoutService --> Order

Rủi ro khi Move Method máy móc:
        CheckoutService --> Order
               ^            |
               +------------+
        Order lại gọi service để lấy chính sách
~~~

Nếu Order cần lấy tax policy bên ngoài, cân nhắc service cung cấp **kết quả policy** cho một phương thức domain, hoặc một abstraction/domain service phù hợp. Điều cần tránh là hai lớp nắm chặt implementation của nhau và buộc khởi tạo theo thứ tự không rõ.

## 10. Chọn chủ sở hữu theo lý do thay đổi

Một kỹ thuật hữu ích là viết **danh sách các nguyên nhân khiến code phải sửa**:

| Loại thay đổi | Nơi thường chịu trách nhiệm | Điều không nên làm |
| --- | --- | --- |
| Quy tắc quota không vượt limit | **CampaignQuota** hoặc aggregate sở hữu quota | Đặt công thức ở mỗi controller/job |
| Thêm cổng thanh toán mới | Payment adapter/application orchestration | Làm Order biết mọi giao thức thanh toán |
| Đổi format JSON của carrier | Adapter giao tiếp carrier | Rải tên field wire format vào entity |
| Đổi nhãn và màu giao diện | Presentation/read model | Chuyển CSS/UI logic vào domain |
| Đổi quy tắc cộng/trừ tồn kho | Inventory aggregate, transaction boundary phù hợp | Cho caller ghi hai field độc lập |
| Đổi lịch retry khi gọi đối tác | Application/infrastructure service | Đặt network retry vào entity thuần |
| Đổi cách tính “đã vượt hạn mức” | Owner của quota policy hoặc aggregate theo đặc tả | Sao chép ngưỡng ở service và batch job |

Nếu hai thay đổi thuộc **hai lý do độc lập**, ép chúng vào cùng một method có thể tạo **Large Class** hoặc làm phụ thuộc rộng hơn. Refactoring tốt **di chuyển tri thức về đúng chỗ**, không chỉ di chuyển dòng code.

## 11. Kiểm chứng bảo toàn hành vi khi thu hẹp giao diện

### 11.1. Hợp đồng cần rà soát

- **Public surface:** tên method, visibility, constructor, tham số, kiểu trả về, sự kiện, callback và extension point.
- **Giá trị và invariant:** ngưỡng, cách làm tròn, thứ tự phép tính, miền đầu vào và trạng thái sau mỗi thao tác.
- **Lỗi:** loại exception, message, thời điểm validation và trạng thái nếu thao tác thất bại.
- **Side effect:** số lần gọi DB, ghi audit, phát event, cache invalidation và thứ tự thực thi.
- **Object identity:** việc trả một snapshot thay vì tham chiếu sống có thể là thay đổi hợp đồng nếu caller phụ thuộc identity.
- **Concurrency:** việc chuyển kiểm tra và cập nhật vào một method đồng bộ không tự tạo transaction nguyên tử trên nhiều process.
- **Runtime coupling:** reflection, serialization, ORM, plugin hoặc framework có thể dùng property mà phân tích tĩnh không thấy.
- **Versioning:** setter hoặc delegate public có được hỗ trợ ở những phiên bản còn consumer không?

### 11.2. Tách các loại thay đổi

**Refactoring thuần:** đưa phép kiểm tra quota vào **CampaignQuota.allocate** nhưng giữ facade và getter/setter cũ với cùng behavior.

**Đổi API:** xóa **setAllocated**, ép caller dùng method domain hoặc đổi cấu trúc kiểu dữ liệu public. Việc này có thể tốt cho thiết kế nhưng cần migration hoặc version mới.

**Sửa lỗi:** thay một lần check–then–set không nguyên tử bằng transaction hoặc compare-and-swap, hoặc sửa một bất biến trước đây không được bảo vệ. Đây là thay đổi hành vi khi có tranh chấp và phải có test riêng.

**Thay nghiệp vụ:** đổi từ quota tổng sang quota theo tenant, thay ngưỡng hoặc chính sách phân bổ. Không nên giấu trong PR “Move Method”.

Trong review, tách các loại thay đổi giúp người đọc biết test nào chứng minh **không đổi hành vi**, test nào xác nhận **hành vi mới**.

## 12. Khi nào không nên chuyển logic vào entity?

### Trường hợp A — Phụ thuộc vào dữ liệu ngoài

Quyết định phê duyệt thanh toán có thể cần trạng thái từ một service bên ngoài. Đưa một HTTP client vào **Order** chỉ để giảm số getter có thể khiến domain phụ thuộc hạ tầng. Nên để application service lấy kết quả ngoài rồi truyền quyết định hoặc dữ liệu cần thiết vào một hành vi domain có nghĩa.

### Trường hợp B — Dữ liệu chỉ phục vụ đọc hoặc trình bày

Một trang báo cáo cần bảng tổng hợp từ nhiều aggregate. Read model/DTO được thiết kế cho phép đọc nhiều field có thể là hợp đồng tốt. Không cần bọc mọi property bằng lời gọi riêng qua domain entity nếu điều đó chỉ tăng lớp trung gian.

### Trường hợp C — Quy tắc thuộc nhiều owner

Một workflow cần cập nhật Order, Inventory và Payment trong nhiều giao dịch. Không object nào nhất thiết “sở hữu toàn bộ” workflow. Chọn orchestration ở tầng phù hợp và để từng aggregate bảo vệ bất biến riêng.

### Trường hợp D — Chi phí tạo facade vượt lợi ích

Một class chứa 50 method **getA().getB().getC()** mà không thêm ngữ nghĩa thường chỉ che cấu trúc bằng nhiều ủy quyền. Nếu consumer hợp lệ cần một tập dữ liệu để xuất báo cáo, một DTO snapshot có thể rõ ràng hơn.

**Quy tắc thực dụng:** di chuyển **hành vi đúng thuộc owner**, không di chuyển mọi thứ *đang dùng dữ liệu của owner*.

## 13. Bằng chứng và chỉ số giúp quyết định

| Bằng chứng/chỉ số | Có ích để đánh giá | Giới hạn |
| --- | --- | --- |
| Số getter/setter mà một consumer cần gọi | Mức consumer hiểu về cấu trúc bên trong | DTO dùng cho đọc có thể có nhiều field mà vẫn hợp lý |
| Số nơi tự kiểm tra cùng invariant | Nguy cơ quy tắc bị nhân bản | Phải xác minh đó thật sự là cùng chính sách |
| Số lần sửa đồng thời entity và service | **Change coupling** do phụ thuộc chi tiết | Hai thay đổi cùng commit chưa chắc có cùng nguyên nhân |
| Số setter public hoặc điểm ghi state | Độ rộng quyền cập nhật | Một API public đã cam kết không tự là smell |
| Số mock method không liên quan trong test consumer | Interface có thể quá rộng | Một integration test có thể cần nhiều dependency hợp lệ |
| Số dependency vòng và initialization workaround | Nguy cơ coupling và lifecycle khó kiểm soát | Có callback/protocol chủ đích được thiết kế rõ |
| Lỗi khi thay field hoặc policy | Bằng chứng trực tiếp của phụ thuộc quá sâu | Cần dữ liệu thực tế, không suy từ cảm giác |
| Chi phí thay đổi một yêu cầu tương đương | Khả năng bảo trì sau refactor | Phải so sánh cùng mức độ phức tạp |

Một chỉ số đơn lẻ không đủ để kết luận. Ví dụ **giảm số method từ 8 xuống 2** là tốt nếu làm dependency rõ hơn, nhưng không tốt nếu hai method còn lại trả một **GlobalContext** mutable khiến caller sửa bất cứ thứ gì.

## 14. Quy trình refactoring an toàn

1. **Mô tả triệu chứng cụ thể.** Ví dụ “service phải đọc hai field rồi gọi setter để giữ bất biến quota”; tránh nhận xét chung “hai lớp quá thân”.
2. **Ghi sơ đồ quan hệ.** Consumer gọi những method nào, đọc/ghi state nào, có callback, reflection, I/O hoặc phụ thuộc vòng không?
3. **Xác định nguồn sự thật.** Đặc tả, người sở hữu invariant, hợp đồng API và lịch sử thay đổi phải được dùng để phân biệt trách nhiệm.
4. **Đặt giả thuyết có phản chứng.** “Quota nên sở hữu allocate”; điều phản chứng có thể là policy phân bổ thật sự do hệ thống ngoài quyết định hoặc caller được phép chọn nhiều cách phân bổ.
5. **Ghi baseline test.** Giá trị, biên, lỗi, trạng thái sau lỗi và setter/consumer cũ. Với I/O, ghi thêm test contract/integration về side effect.
6. **Chuyển một hành vi nhỏ.** Đưa phần kiểm tra và cập nhật thuộc owner vào một method rõ nghĩa; giữ public facade nếu cần.
7. **Thu hẹp dependency của consumer.** Khi hợp đồng cho phép, dùng interface nhỏ hoặc query có ngữ nghĩa. Tránh tạo God Facade, GodContext hay nhiều tầng factory vô ích.
8. **Đọc lại tất cả điểm gọi.** Tìm nơi khác vẫn tự phối hợp getter/setter; không tự thay những quy tắc độc lập.
9. **Kiểm tra tương thích.** Caller ngoài repo, version, ORM/serializer, reflection, plugin, test loại lỗi và tính nhất quán dữ liệu.
10. **Tách migration API khỏi refactoring.** Chỉ xóa getter/setter cũ khi đã xác minh điều kiện hỗ trợ.
11. **Đánh giá kết quả.** Consumer còn phải biết bao nhiêu chi tiết? Bất biến có ít đường ghi hơn không? Thay quy tắc có ít điểm sửa hơn không?

Sơ đồ lựa chọn:

~~~text
Consumer phụ thuộc sâu vào object khác
                  |
                  v
       Đó là hợp đồng đọc hợp lệ?
             /           \
           Có            Chưa rõ / không
           |                   |
   Giữ read model,           Xác minh owner
   kiểm tra coupling              |
                            +-----+------+
                            |            |
                      Logic thuộc    Logic thuộc
                       owner state    I/O/policy ngoài
                            |            |
                       Move Method    Giữ điều phối
                            |         ở service, giảm
                            |         chi tiết lộ ra
                            +-----+------+
                                  |
                                  v
                       Giữ API cũ nếu cần
                                  |
                                  v
                       Test hợp đồng + review
~~~

## 15. Những sai lầm thường gặp

**Chỉ thay field public bằng getter/setter.** Consumer vẫn phải biết công thức, thứ tự và cách giữ bất biến. Hãy cân nhắc hành vi domain có tên rõ.

**Xóa toàn bộ getter hoặc setter trong cùng PR.** Public API, SDK, plugin hoặc serializer có thể phụ thuộc vào chúng. Cần kế hoạch tương thích trước khi thu hẹp bề mặt công khai.

**Move Method chỉ vì method đọc nhiều field.** Một report formatter đọc nhiều trường của DTO không có nghĩa domain entity nên biết cách xuất PDF.

**Tạo một God Facade.** Chuyển mọi chuỗi getter vào một class trung gian nhưng class đó vẫn biết tất cả cấu trúc bên dưới, khiến một thay đổi tiếp tục lan rộng.

**Bỏ qua invariant và lỗi.** Đưa logic sang entity nhưng đổi điều kiện **>** thành **>=**, đổi thứ tự validation hoặc đặt setter mới bỏ qua kiểm tra sẽ làm sai hợp đồng.

**Đưa I/O vào domain để “gần dữ liệu”.** Entity có thể bị ràng buộc với HTTP, database hoặc vendor SDK không phù hợp với trách nhiệm.

**Đổi dependency rộng thành một Context Object rộng khác.** Consumer vẫn biết nhiều chi tiết hơn cần thiết; đây là chuyển hình thức chứ chưa giảm coupling.

**Giả định gọi một method là nguyên tử trong mọi hệ thống.** Một method cập nhật field trong bộ nhớ có thể đúng cho một instance tuần tự, nhưng nhiều process cần transaction/locking hoặc kiểm tra phiên bản.

**Đồng nhất Feature Envy với Inappropriate Intimacy.** Feature Envy thường nhấn mạnh một method quan tâm nhiều đến dữ liệu của object khác; Inappropriate Intimacy có thể bao gồm hai chiều phụ thuộc, việc dùng nội bộ và điều phối trạng thái rộng hơn.

**Dựa vào IDE báo 0 references để xóa.** Caller từ reflection, cấu hình, package bên ngoài hoặc consumer cũ có thể không xuất hiện trong repository.

## 16. Tình huống luyện tập

### Tình huống A — Tính điểm thưởng bằng nhiều getter

**RewardsService** đọc **account.getBalance()**, **getReserved()**, **getLevel()**, rồi gọi **setReserved()** khi đổi điểm. Những rule hợp lệ phải bảo đảm điểm giữ không vượt số dư.

**Câu hỏi:** Phần nào nên chuyển sang Account hoặc một owner phù hợp? Phần nào có thể ở service?

**Gợi ý:** Quy tắc cập nhật bất biến của điểm nên nằm gần state. Nếu mức thưởng phụ thuộc chương trình khuyến mãi từ dịch vụ khác, service có thể điều phối lấy policy rồi gọi hành vi domain. Cần test biên, lỗi, thứ tự và API public cũ.

### Tình huống B — Controller lần theo nhiều tầng

Controller dùng **order.customer.account.preferences.locale** để chọn ngôn ngữ hiển thị. **preferences** là DTO chỉ đọc và không có cập nhật trạng thái.

**Câu hỏi:** Có buộc phải thêm **order.getLocale()**?

**Gợi ý:** Không. Kiểm tra đó là read model có chủ đích hay controller đang phụ thuộc vào entity nội bộ dễ thay đổi. Một query/DTO phù hợp có thể đủ; tạo wrapper cho mọi field không tự làm thiết kế tốt hơn.

### Tình huống C — Public setter bị dùng bởi plugin

Nhóm muốn xóa **setAllocated** sau khi chuyển logic sang **CampaignQuota.allocate**. Một plugin cũ vẫn dùng setter để phục hồi snapshot.

**Câu hỏi:** Vì sao không được xóa ngay và nên làm gì?

**Gợi ý:** Plugin là consumer của API đã công bố. Có thể giữ setter tương thích, thiết kế một API restore có hợp đồng riêng và lập kế hoạch version/deprecation. Chỉ loại bỏ setter sau khi đã xử lý phạm vi hỗ trợ; dùng contract test ở biên plugin.

### Tình huống D — Move Method gây phụ thuộc vòng

Một **ShippingService** quyết định điều kiện giao hàng qua policy bên ngoài. Người phát triển chuyển toàn bộ method vào **Order**, rồi cho Order gọi ngược **ShippingService** qua singleton để lấy policy.

**Câu hỏi:** Sự chuyển dịch này đã làm giảm coupling chưa?

**Gợi ý:** Có thể chưa; đã tạo vòng phụ thuộc và khiến Order biết hạ tầng. Cân nhắc để service lấy kết quả policy, sau đó gọi hành vi domain có ngữ nghĩa với dữ liệu cần thiết. Không nhét toàn bộ orchestration vào entity.

### Tình huống E — Hai lớp sửa lẫn state của nhau

**Cart** và **PromotionEngine** cùng đọc/ghi danh sách discount của nhau, mỗi lớp gọi setter ở lớp kia để “đồng bộ”.

**Câu hỏi:** Bằng chứng nào cần tìm và hướng xử lý nào có thể phù hợp?

**Gợi ý:** Vẽ owner của discount, kiểm tra bất biến và nguồn sự thật, lịch sử lỗi cập nhật thiếu, callback và transaction. Có thể đặt quyết định áp dụng discount ở owner phù hợp và dùng sự kiện/kết quả rõ nghĩa thay vì hai bản mutable phải đồng bộ thủ công. Không tự giải quyết bằng cách thêm nhiều delegate.

### Tình huống F — Test phải dựng cả repository lớn

Một component chỉ cần truy vấn email khách hàng nhưng constructor yêu cầu **CustomerDirectory** với 12 method đọc/ghi và fake test phải cài đủ.

**Câu hỏi:** Thu hẹp interface có giúp không? Có cần xây lại toàn bộ repository?

**Gợi ý:** Có thể dùng một interface phía consumer chỉ gồm **findById** hoặc một query **emailById** nếu đã có hợp đồng phù hợp. Với TypeScript, dùng **Pick** hoặc kiểu nhỏ có thể giảm yêu cầu của fake mà không đổi runtime. Tránh tạo abstraction phức tạp vượt nhu cầu.

## 17. Checklist trước khi thu hẹp giao diện hoặc Move Method

1. **Dấu hiệu:** Consumer cần biết cấu trúc state, công thức bất biến hay chỉ đọc một DTO hợp lệ?
2. **Chủ sở hữu:** Ai thật sự có quyền thay đổi dữ liệu và quy tắc? Đó là aggregate, domain service, adapter hay application service?
3. **Nguồn sự thật:** Đặc tả, người phụ trách, test và lịch sử thay đổi có xác nhận ownership không?
4. **Đường gọi:** Những getter/setter, callback, plugin, reflection, ORM và config nào đang dùng chi tiết đó?
5. **Hợp đồng:** API, exception, thứ tự validation, return value và identity có được bảo toàn?
6. **Bất biến:** Mọi đường ghi state có kiểm tra đúng cùng quy tắc không?
7. **Tác dụng phụ:** Có I/O, audit, event, transaction, retry hoặc lock phải giữ ở tầng điều phối không?
8. **Phương án nhỏ nhất:** Move Method, Encapsulate Collection, Hide Delegate, Extract Interface hay giữ nguyên có phù hợp?
9. **Narrow interface:** Consumer mới còn cần biết bao nhiêu method? Có tạo Context/Facade quá rộng không?
10. **Tương thích:** Setter, constructor, schema hoặc extension point public có cần adapter/deprecation trước khi loại bỏ không?
11. **Kiểm thử:** Đã có test biên, lỗi, trạng thái sau lỗi và integration/contract test khi cần chưa?
12. **Kết quả:** Thay quy tắc trong tương lai có ít nơi sửa và ít phụ thuộc chi tiết hơn không?

## Ghi nhớ

- **Inappropriate Intimacy xuất hiện khi một thành phần cần hiểu hoặc điều khiển nội bộ của thành phần khác quá sâu**, làm tăng coupling và nguy cơ sửa lan rộng.
- **Thu hẹp giao diện của consumer** giúp làm rõ năng lực thật sự cần dùng; tránh yêu cầu cả một API lớn chỉ để gọi một method.
- **Chuyển hành vi về nơi sở hữu dữ liệu và bất biến** có thể giảm getter/setter orchestration, nhưng không có nghĩa đưa mọi chính sách ngoại vi và I/O vào entity.
- **Refactoring phải bảo toàn hợp đồng công khai:** có thể chuyển logic vào owner mà giữ facade/setter cũ trong giai đoạn tương thích; xóa public API là thay đổi riêng cần migration.
- **Chọn giải pháp bằng ngữ cảnh, test và bằng chứng thay đổi**, không dựa duy nhất vào số dấu chấm, số getter hoặc số dòng code.
