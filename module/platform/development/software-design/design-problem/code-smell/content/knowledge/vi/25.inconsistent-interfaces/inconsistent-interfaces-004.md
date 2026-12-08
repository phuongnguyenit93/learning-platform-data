# Thống nhất thuật ngữ và chữ ký khi ý nghĩa sử dụng tương thích

Trong cùng một hệ thống, một module gọi thao tác tìm khách hàng là **loadCustomer(id)**, module khác dùng **getByCustomerId(id)**, còn module thứ ba dùng **findById(id)**. Có nơi trả **null** khi không tìm thấy; có nơi ném lỗi. Một lập trình viên muốn “đồng bộ interface” bằng cách đổi tất cả thành **getCustomer(id)**. Nhưng nếu chỉ thống nhất tên mà không kiểm tra **ý nghĩa, đầu vào, đầu ra, lỗi và tác dụng phụ**, API mới có thể nhất quán về hình thức mà sai về hợp đồng.

**Inconsistent Interfaces** (*giao diện thiếu thống nhất*) trở thành code smell khi những thao tác **thật sự tương đương về ngữ nghĩa** lại buộc caller nhớ các tên gọi, kiểu tham số, thứ tự, đơn vị hoặc quy tắc sử dụng khác nhau một cách không có lý do. Điều này làm tăng tải nhận thức, tạo adapter rải rác và khiến thay đổi lan qua nhiều module. Ngược lại, hai thao tác khác nhau về bản chất **không nên bị ép mang một tên hoặc chữ ký giống nhau** chỉ để đạt sự đồng bộ thị giác.

Bài thuộc chương **Giao diện thiếu thống nhất** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là học nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Trọng tâm của bài này là **chỉ thống nhất thuật ngữ và chữ ký khi ý nghĩa sử dụng đã được xác minh là tương thích**, đồng thời bảo vệ caller đang dùng API cũ.

## 1. Giao diện thiếu thống nhất là gì?

Một API là **giao diện sử dụng** mà consumer nhìn thấy: tên phương thức, tham số, kiểu trả về, cách biểu diễn thiếu dữ liệu, ngoại lệ, trạng thái, bất đồng bộ và các điều kiện tiền/hậu. Interface trong bài **không chỉ có nghĩa là từ khóa interface của TypeScript/Java**.

Ví dụ hai nhóm phát triển viết hai hàm:

~~~ts
lookupCustomer(customerId: string): Customer | null
getByCustomerId(id: string): Customer | null
~~~

Nếu cả hai cùng tra **khóa định danh khách hàng**, cùng trả object khách hàng hoặc **null**, cùng kiểm tra đầu vào, cùng quyền truy cập và không có tác dụng phụ khác, đây là ứng viên cho **một khái niệm thống nhất**. Nhưng nếu **lookupCustomer** gọi API bên ngoài và có thể chờ đồng bộ, còn **getByCustomerId** chỉ tra cache bất biến thì sự giống nhau của kiểu tham số chưa đủ chứng minh hai thao tác có cùng hợp đồng.

### Các biểu hiện thường gặp

- Cùng một hành vi được đặt nhiều tên: **load/find/get/lookup/fetch** không có quy ước và không có khác biệt thực tế.
- Cùng một nhóm tham số nhưng thứ tự đảo qua các API: **(amountVnd, ratePercent)** so với **(ratePercent, amountVnd)**.
- Có nơi truyền **CustomerId**, nơi khác truyền **string** không thể hiện đơn vị hoặc miền giá trị, khiến caller phải tự ép đổi.
- Cùng quy tắc nhưng một API nhận ba tham số rời, API khác nhận object tùy chọn với mặc định khác.
- Hai loại service cùng trách nhiệm nhưng một bên trả **null**, bên kia trả **undefined** hoặc ném lỗi mà không có lý do đã được ghi.
- Một lời gọi tên **save** lúc thì tạo mới, lúc thì chỉ cập nhật, lúc thì upsert, khiến caller khó biết tác dụng phụ.
- Adapter và controller phải nhớ cách “dịch” nhiều lần giữa các API giống ý nghĩa.
- Thay đổi một khái niệm nghiệp vụ phải sửa nhiều wrapper hoặc phép chuyển đổi tương tự nhau.

**Không phải mọi khác biệt là code smell.** Một hệ thống có thể cố ý hỗ trợ cả **find** (không tìm thấy trả null) và **require** (không tìm thấy ném lỗi), bởi caller có nhu cầu khác nhau. Khi đó dùng hai tên phân biệt là **tăng độ rõ nghĩa**, không phải sự thiếu nhất quán cần xóa.

## 2. “Tương thích” không chỉ là cùng kiểu dữ liệu

Hai phương thức có chữ ký TypeScript giống nhau vẫn có thể khác hợp đồng:

~~~ts
// Cùng nhận string, cùng trả number.
function priceInVnd(productId: string): number;
function weightInGrams(productId: string): number;
~~~

Chúng không thể thay thế nhau chỉ vì cùng kiểu **number**. Tương tự, hai hàm cùng trả **Customer | null** chưa chắc tra cùng một khóa, cùng phạm vi quyền hoặc cùng thời điểm dữ liệu.

Một cách kiểm tra là mô tả hợp đồng có thể quan sát:

| Khía cạnh | Câu hỏi bắt buộc |
| --- | --- |
| **Ý định nghiệp vụ** | Caller đang yêu cầu cùng một việc, hay chỉ đang thao tác trên cùng loại dữ liệu? |
| **Đầu vào** | Cùng loại ID, đơn vị, miền giá trị, tham số mặc định, thứ tự và validation không? |
| **Kết quả** | Cùng loại dữ liệu, ý nghĩa **null/undefined**, thứ tự, tính mutable, object identity và định dạng không? |
| **Lỗi** | Cùng loại exception, thông điệp, thời điểm kiểm tra và điều kiện không tìm thấy không? |
| **Tác dụng phụ** | Có ghi DB, cache, event, audit, retry hoặc thay state không? Số lần và thứ tự có giống không? |
| **Đồng bộ/bất đồng bộ** | Một bên trả ngay, bên kia trả Promise/Future hoặc stream? Cancellation/timeout có khác không? |
| **Phạm vi dữ liệu** | Cùng tenant, cùng quyền truy cập, mức nhất quán, độ mới của cache và nguồn sự thật không? |
| **Vòng đời** | Collaborator dùng theo request hay singleton, kết quả có được cache và giữ tham chiếu không? |
| **Khả năng thay thế** | Consumer của A có thể sử dụng B mà vẫn nhận đúng điều đã cam kết không? |
| **Tương thích phiên bản** | API này đã được public, dùng qua plugin, reflection, cấu hình hoặc SDK chưa? |

**Khả năng thay thế dưới hợp đồng** quan trọng hơn độ tương tự của tên. Nếu một caller phải thêm nhiều **if**, **try/catch**, biến đổi đơn vị hoặc điều kiện đặc biệt để dùng API mới thì hai giao diện **chưa thực sự đồng nghĩa ở ranh giới đó**.

### Ba mức thống nhất

1. **Thống nhất thuật ngữ:** dùng cùng từ vựng cho cùng khái niệm, chẳng hạn **customerId** luôn là khóa định danh khách hàng; không gọi lúc là **code** nếu code mang nghĩa khác.
2. **Thống nhất hình dạng:** sắp xếp và biểu diễn tham số, kiểu kết quả, tên method, đơn vị, cấu trúc request/response một cách dự đoán được.
3. **Thống nhất hành vi:** mọi triển khai tuân thủ cùng tiền điều kiện, hậu điều kiện, lỗi, tác dụng phụ và hợp đồng thời gian.

Đừng dừng ở mức 1–2 rồi kết luận có thể hoán đổi implementation. Một interface có cùng tên method nhưng hành vi khác nhau có thể nguy hiểm hơn việc giữ hai API riêng được đặt tên chính xác.

## 3. Lập bản đồ thuật ngữ trước khi đổi tên

Một từ dễ mang nhiều nghĩa giữa các bounded context. Ví dụ:

| Thuật ngữ | Có thể đang được hiểu là | Quy tắc chẩn đoán |
| --- | --- | --- |
| **customerId** | Khóa nội bộ của khách hàng | Kiểm tra có đồng nhất với customerCode/phone/email không |
| **customerCode** | Mã do bộ phận kinh doanh hoặc đối tác cấp | Không tự đổi thành ID nếu có thể đổi/không duy nhất |
| **load** | Tải dữ liệu, có I/O hoặc lazy loading | Không tự đồng nhất với lookup trong bộ nhớ |
| **find** | Tra cứu, trường hợp vắng mặt có thể là bình thường | Quy tắc tên không thay contract thật |
| **get** | Lấy dữ liệu; ở một số codebase có thể mặc định phải tồn tại | Không suy mặc định get luôn ném lỗi |
| **require** | Yêu cầu tồn tại, nếu thiếu là lỗi | Chỉ dùng nếu hành vi ném lỗi được xác định |
| **save** | Ghi dữ liệu | Phải phân biệt create/update/upsert/idempotent |
| **price/amount** | Có thể là giá trước thuế, sau thuế hoặc chiết khấu | Làm rõ currency, gross/net và thời điểm tính |
| **rate** | Phần trăm 10 hay tỷ lệ 0,1 | Nếu sai đơn vị, TypeScript number không phát hiện |
| **delete** | Xóa vật lý hoặc ẩn bản ghi | Không đồng nghĩa với deactivate/archive |

Trước khi chọn tên chung, hãy hỏi **ai sở hữu từ vựng**: nhóm domain, hợp đồng API đã công bố, tài liệu tích hợp hay chuẩn dữ liệu nội bộ? Nếu các context sử dụng thuật ngữ khác nhau vì nghĩa khác nhau, nên giữ tên khác và chỉ dùng adapter ở ranh giới chuyển đổi khi cần.

### Quy tắc đặt tên nên mô tả sự thật

Thay **getCustomer** thành **findCustomerById** có thể làm rõ điều kiện không tìm thấy, nhưng bản thân tên mới **không** tạo ra semantics đó. Phải kiểm chứng method thực sự tra theo **ID** và **có thể trả null**, không thêm giả định từ tên.

## 4. Khi nào không nên đồng bộ giao diện?

| Cặp API | Vì sao chưa tương thích? | Lựa chọn phù hợp hơn |
| --- | --- | --- |
| **findById(id): Customer | null** và **requireById(id): Customer** | Một bên chấp nhận vắng mặt, một bên ném lỗi | Giữ hai method với tên thể hiện khác biệt; có thể dùng chung lookup bên trong |
| **deleteOrder(id)** và **archiveOrder(id)** | Xóa dữ liệu và thay trạng thái lưu trữ khác nhau | Không đổi tên cho giống nhau |
| **getCurrentPrice(id)** và **getHistoricalPrice(id, at)** | Khác thời điểm dữ liệu | Làm rõ thời gian, không bỏ tham số |
| **readCached(id)** và **fetchFresh(id)** | Khác độ mới dữ liệu và I/O | Giữ hợp đồng consistency/timeout tách biệt |
| **createPayment(input)** và **ensurePaymentExists(input)** | Có thể khác idempotency | Xác minh tác dụng phụ và quy tắc chống trùng |
| **amountInVnd** và **amountInUsd** | Đơn vị tiền khác | Dùng tên/kiểu biểu thị tiền tệ, chuyển đổi ở boundary |
| **listCustomers()** và **searchCustomers(criteria)** | Một bên toàn bộ, một bên lọc/sắp xếp/phân trang | Không ép cùng method nếu nghĩa khác |
| **getForAdmin(id)** và **getForUser(id)** | Khác quyền nhìn dữ liệu | Giữ authorization scope, không trộn để giảm số method |

Việc giữ hai tên cho **hai hợp đồng khác nhau** là thiết kế thống nhất về **nguyên tắc**, không phải thất bại của refactoring. Mục tiêu là caller dự đoán được phương thức nào đáp ứng yêu cầu của họ.

## 5. Ví dụ chính: hai API tra cứu khách hàng trùng nghĩa

Giả sử một ứng dụng có hai service lâu đời: **WebCustomerService** cung cấp **loadCustomer(customerId)** và **BatchCustomerService** cung cấp **getByCustomerId(id)**. Cả hai nhận cùng một **ReadonlyMap** ở constructor và chỉ thực hiện phép tra cứu theo khóa nội bộ. Sau khi kiểm tra các caller, đội phát triển xác minh rằng đây là **cùng một hoạt động**, không phải load từ mạng khác với tra cache.

### 5.1. Hợp đồng đã xác minh trong ví dụ

1. **Customer.id** và tham số **customerId/id** đều là **chuỗi khóa nội bộ**, không phải email, số điện thoại hay mã đối tác.
2. Hai constructor nhận một **ReadonlyMap<string, Customer>** hiện có. Map là nguồn dữ liệu ổn định trong lúc mỗi lời gọi chạy; không có logic I/O hoặc hook ngầm trong ví dụ.
3. Với **customerId === ""**, cả hai method ném **RangeError("EMPTY_CUSTOMER_ID")** **trước khi** gọi **Map.get**.
4. Với chuỗi khác rỗng, thực hiện **đúng một lần** **index.get(customerId)**. Nếu không có key, trả **null**; nếu có, trả **chính object Customer** từ map, không sao chép.
5. Không tự **trim**, viết hoa, chuyển mã hoặc loại bỏ dấu cách. Chuỗi **"   "** là một khóa hợp lệ theo hợp đồng minh họa, dù có thể không tồn tại trong index.
6. Nếu map được caller cập nhật giữa hai lời gọi, service dùng **cùng tham chiếu map** và thấy dữ liệu mới trong lời gọi sau.
7. Hai method chạy **đồng bộ**, không ghi state, không phát event, không retry và không thay map.
8. Class, constructor và method cũ là **API public**; các consumer hiện tại phải tiếp tục sử dụng được mà không đổi chữ ký.
9. Các trường **Customer** được coi là read-only theo type; không có caller hợp lệ phụ thuộc vào tên property private của service thông qua reflection.

Các dữ liệu và tên lớp là **ví dụ giả định**, không đại diện cho một dự án thật. Điều quan trọng là hai API đã được xác nhận cùng **đầu vào, kết quả, lỗi, identity, số lần truy cập và vòng đời**. Nếu có khác biệt thực tế, không được ép chúng chung chỉ vì code giống nhau.

### 5.2. Trước: hai giao diện khác tên, lặp cả validation

~~~ts
// customer.ts — phiên bản trước
export type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

export class WebCustomerService {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  loadCustomer(customerId: string): Customer | null {
    if (customerId.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(customerId) ?? null;
  }
}

export class BatchCustomerService {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  getByCustomerId(id: string): Customer | null {
    if (id.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(id) ?? null;
  }
}
~~~

Hai đoạn logic trong service có **cùng trách nhiệm** và **cùng lý do thay đổi**: kiểm tra khóa và tra khách hàng. Nếu về sau hợp đồng cho phép một định dạng ID khác, hai nơi có thể bị cập nhật lệch nhau. Đây là ứng viên hợp lý để tập trung hành vi.

Tuy nhiên, **đổi cả hai tên method cũ thành findById ngay lập tức** sẽ phá consumer đang gọi **loadCustomer** hoặc **getByCustomerId**. Vì vậy cần phân biệt **giao diện chuẩn cho code mới** và **giao diện tương thích cho code cũ**.

### 5.3. Sau: một tên chuẩn, hai adapter giữ API cũ

Phiên bản sau là **một module hoàn chỉnh thay thế phiên bản trước**:

~~~ts
// customer.ts — phiên bản sau
export type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

/**
 * Giao diện chuẩn cho phép tra cứu theo customerId:
 *  - chuỗi rỗng: RangeError("EMPTY_CUSTOMER_ID")
 *  - không có key: null
 *  - có key: chính Customer object trong index
 */
export class IndexedCustomerDirectory {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  findById(customerId: string): Customer | null {
    if (customerId.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(customerId) ?? null;
  }
}

export class WebCustomerService {
  private readonly directory: IndexedCustomerDirectory;

  constructor(index: ReadonlyMap<string, Customer>) {
    this.directory = new IndexedCustomerDirectory(index);
  }

  // Giữ tên và chữ ký cho web consumer đã tồn tại.
  loadCustomer(customerId: string): Customer | null {
    return this.directory.findById(customerId);
  }
}

export class BatchCustomerService {
  private readonly directory: IndexedCustomerDirectory;

  constructor(index: ReadonlyMap<string, Customer>) {
    this.directory = new IndexedCustomerDirectory(index);
  }

  // Giữ tên và chữ ký cho batch consumer đã tồn tại.
  getByCustomerId(id: string): Customer | null {
    return this.directory.findById(id);
  }
}
~~~

**Điều được thống nhất:** một nơi sở hữu quy tắc tra cứu và một tên **findById(customerId)** cho những caller mới cần thao tác này. Hai wrapper cũ không tự lặp validation; lỗi hoặc thay đổi hành vi sau này có một nơi thực thi.

**Điều được giữ ở biên:** tên và chữ ký hai class cũ, constructor nhận map, kết quả **Customer | null**, ngoại lệ **EMPTY_CUSTOMER_ID**, nguyên trạng chuỗi có khoảng trắng, số lần gọi **Map.get** và object identity. Một wrapper không snapshot map; nó giữ cùng nguồn tham chiếu thông qua **IndexedCustomerDirectory**.

**Giới hạn:** class **IndexedCustomerDirectory** là một lựa chọn tổ chức, không phải yêu cầu mọi dự án tạo thêm class. Với module nhỏ và không có nhu cầu sử dụng directory độc lập, một **hàm private chung** nhận map và customerId có thể đơn giản hơn. Chọn hình thức ít tầng nhất đáp ứng đúng phạm vi; tránh **Premature Generalization**.

### 5.4. Sơ đồ tương thích

~~~text
Caller web cũ                  Caller batch cũ
     |                              |
     v                              v
loadCustomer(id)                getByCustomerId(id)
     |                              |
     +--------------+---------------+
                    |
                    v
          IndexedCustomerDirectory
                 findById(id)
                    |
                    v
            ReadonlyMap.get(id)

Caller mới có thể nhận trực tiếp IndexedCustomerDirectory
hoặc một kiểu nhỏ chỉ cần findById(id).
~~~

Không cần sửa ngay mọi caller để đạt lợi ích **giảm code lặp và định nghĩa hành vi**. Để hoàn tất quá trình chuẩn hóa API, đội ngũ có thể dần chuyển caller mới sang tên chuẩn, đo nơi còn dùng wrapper và ngừng hỗ trợ chúng **chỉ khi hợp đồng/versioning cho phép**.

## 6. Test chứng minh hai giao diện tương đương về ngữ nghĩa

Bộ test **Vitest** sau có thể chạy trên **phiên bản trước và sau** nhờ sử dụng đúng class và method public đã có. Test không giả định class **IndexedCustomerDirectory** tồn tại trong bản trước.

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  BatchCustomerService,
  WebCustomerService,
  type Customer,
} from "./customer";

describe("customer lookup compatibility", () => {
  it("hai API giữ cùng kết quả và đúng object identity", () => {
    const alice: Customer = Object.freeze({
      id: "CUS-1",
      displayName: "An",
    });
    const index = new Map<string, Customer>([
      ["CUS-1", alice],
    ]);
    const web = new WebCustomerService(index);
    const batch = new BatchCustomerService(index);

    expect(web.loadCustomer("CUS-1")).toBe(alice);
    expect(batch.getByCustomerId("CUS-1")).toBe(alice);
  });

  it("không có key thì trả null, không ném lỗi", () => {
    const index = new Map<string, Customer>();

    expect(new WebCustomerService(index).loadCustomer("CUS-9"))
      .toBeNull();
    expect(new BatchCustomerService(index).getByCustomerId("CUS-9"))
      .toBeNull();
  });

  it("giữ RangeError nếu ID là chuỗi rỗng", () => {
    const index = new Map<string, Customer>();
    const getSpy = vi.spyOn(index, "get");

    expect(() => new WebCustomerService(index).loadCustomer(""))
      .toThrow(new RangeError("EMPTY_CUSTOMER_ID"));
    expect(() => new BatchCustomerService(index).getByCustomerId(""))
      .toThrow(new RangeError("EMPTY_CUSTOMER_ID"));
    expect(getSpy).not.toHaveBeenCalled();
  });

  it("không tự trim khóa và chỉ lookup một lần", () => {
    const alice: Customer = {
      id: "CUS-1",
      displayName: "An",
    };
    const index = new Map<string, Customer>([
      ["CUS-1", alice],
    ]);
    const spy = vi.spyOn(index, "get");
    const web = new WebCustomerService(index);

    expect(web.loadCustomer(" CUS-1 ")).toBeNull();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith(" CUS-1 ");
  });

  it("giữ cùng tham chiếu map khi dữ liệu đổi giữa hai lượt", () => {
    const index = new Map<string, Customer>();
    const web = new WebCustomerService(index);
    const batch = new BatchCustomerService(index);
    const bob: Customer = {
      id: "CUS-2",
      displayName: "Bình",
    };

    expect(web.loadCustomer("CUS-2")).toBeNull();
    index.set("CUS-2", bob);
    expect(web.loadCustomer("CUS-2")).toBe(bob);
    expect(batch.getByCustomerId("CUS-2")).toBe(bob);
  });
});
~~~

**Test này kiểm tra cả kết quả lẫn chi tiết hợp đồng có thể quan sát:** null khi vắng mặt, lỗi trước lookup, không trim khóa, identity và cùng nguồn dữ liệu ở lần gọi sau. Nếu chỉ so kết quả một case phổ biến, một refactor tự thêm **trim()** hoặc snapshot map có thể qua test dù phá caller.

**Không có test nào được chạy trong phạm vi viết bài.** Với thư viện được phát hành, cần thêm compile/contract test từ consumer thật, kiểm tra đường import, declaration file, reflection/DI và phiên bản hỗ trợ. Khi đổi một API liên quan I/O, cần test lỗi, retry và side effect ở boundary tương ứng.

### 6.1. Test cho tên chuẩn mới

Sau khi đã có **IndexedCustomerDirectory**, codebase thực tế nên bổ sung test trực tiếp cho **findById**:

~~~ts
import { IndexedCustomerDirectory } from "./customer";

const index = new Map<string, Customer>([
  ["CUS-1", { id: "CUS-1", displayName: "An" }],
]);
const directory = new IndexedCustomerDirectory(index);

expect(directory.findById("CUS-1")).toBe(index.get("CUS-1"));
expect(directory.findById("UNKNOWN")).toBeNull();
~~~

Các assertion này minh họa nội dung cần kiểm tra và nên được đặt trong một **it/test** phù hợp khi đưa vào suite. Dù API mới có test xanh, adapter cũ vẫn cần kiểm thử trong suốt thời gian được hỗ trợ.

## 7. Thứ tự tham số: khi hai số cùng kiểu vẫn mang nghĩa khác

Một lớp lỗi khó phát hiện xảy ra khi hai hàm tính cùng chính sách nhưng **đảo thứ tự các tham số cùng kiểu**.

~~~ts
// Web: giá tiền trước, phần trăm sau.
webNetPrice(amountVnd: number, discountPercent: number): number;

// Batch: phần trăm trước, giá tiền sau.
batchNetPrice(discountPercent: number, amountVnd: number): number;
~~~

TypeScript thấy cả hai là **(number, number) => number**, nên lời gọi bị đảo thường vẫn biên dịch. Nếu cả hai giá trị đều nằm trong miền hợp lệ, chương trình có thể trả một con số **hợp lệ về kiểu nhưng sai nghiệp vụ**.

### 7.1. Hợp đồng tính toán minh họa

- **amountVnd** là số nguyên an toàn không âm. Nếu sai, ném **RangeError("INVALID_AMOUNT")**.
- **discountPercent** là số hữu hạn từ **0** đến **100**. Nếu sai, ném **RangeError("INVALID_RATE")**.
- Kiểm tra amount trước, rate sau; nếu cả hai sai, lỗi amount xuất hiện trước.
- Kết quả là **Math.round(amountVnd * (100 - discountPercent) / 100)**, tính theo VND.
- Cả hai hàm đồng bộ, không sửa input, không gọi I/O, không có fallback.
- Chữ ký và tên hàm cũ được public, không đổi trong bước refactoring.

### 7.2. Trước: cùng công thức, chữ ký ngược nhau

~~~ts
export function webNetPrice(
  amountVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}

export function batchNetPrice(
  discountPercent: number,
  amountVnd: number
): number {
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}
~~~

Nếu một caller viết **batchNetPrice(80, 20)** vì nhớ thứ tự của **webNetPrice(80, 20)**, cả hai đều qua validation nhưng:

- **webNetPrice(80, 20) = 64**: 80 VND giảm 20%.
- **batchNetPrice(80, 20) = 4**: 20 VND giảm 80%.

Đây là một ví dụ số nhỏ để làm lộ bug **không bị TypeScript bắt**. Với dữ liệu tiền thật, vấn đề có thể khó thấy hơn do các trị số lớn, ghi log không đủ ngữ cảnh hoặc nhiều phép làm tròn.

### 7.3. Sau: đối tượng tham số có tên, adapter giữ cách gọi cũ

~~~ts
export type DiscountQuote = Readonly<{
  amountVnd: number;
  discountPercent: number;
}>;

export function discountedAmountVnd(
  quote: DiscountQuote
): number {
  const { amountVnd, discountPercent } = quote;
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}

export function webNetPrice(
  amountVnd: number,
  discountPercent: number
): number {
  return discountedAmountVnd({
    amountVnd,
    discountPercent,
  });
}

export function batchNetPrice(
  discountPercent: number,
  amountVnd: number
): number {
  return discountedAmountVnd({
    amountVnd,
    discountPercent,
  });
}
~~~

Hàm chuẩn mới biểu đạt chính xác **tên từng tham số**; caller mới có thể viết:

~~~ts
const result = discountedAmountVnd({
  amountVnd: 80,
  discountPercent: 20,
}); // 64
~~~

Hai adapter cũ giữ nguyên **thứ tự tham số khác nhau** để không phá caller hiện tại, nhưng cùng chuyển đổi về một hợp đồng bên trong. Một bước migration sau này có thể đánh dấu chúng deprecated và chuyển consumer dần.

**Không phải lúc nào Parameter Object cũng tốt hơn.** Với một hàm nội bộ nhận một tham số duy nhất hoặc hai tham số khác kiểu rất rõ, thêm object có thể tăng chi phí. Ở đây có lý do cụ thể: hai số cùng kiểu và thứ tự đảo đã tạo nguy cơ nhầm ngữ nghĩa.

### 7.4. Test chống đảo tham số và đổi cách làm tròn

~~~ts
import { describe, expect, it } from "vitest";
import {
  webNetPrice,
  batchNetPrice,
  discountedAmountVnd,
} from "./discount";

describe("discount interface compatibility", () => {
  it("giữ hai chữ ký cũ với thứ tự riêng", () => {
    expect(webNetPrice(80, 20)).toBe(64);
    expect(batchNetPrice(20, 80)).toBe(64);
    expect(batchNetPrice(80, 20)).toBe(4);
  });

  it("hàm chuẩn dùng tên tham số rõ nghĩa", () => {
    expect(discountedAmountVnd({
      amountVnd: 80,
      discountPercent: 20,
    })).toBe(64);
    expect(discountedAmountVnd({
      amountVnd: 0,
      discountPercent: 100,
    })).toBe(0);
  });

  it("giữ làm tròn Math.round ở trường hợp biên", () => {
    expect(webNetPrice(5, 50)).toBe(3);
    expect(batchNetPrice(50, 5)).toBe(3);
  });

  it("giữ thứ tự kiểm tra và loại lỗi", () => {
    expect(() => webNetPrice(-1, 120))
      .toThrow(new RangeError("INVALID_AMOUNT"));
    expect(() => batchNetPrice(120, -1))
      .toThrow(new RangeError("INVALID_AMOUNT"));
    expect(() => discountedAmountVnd({
      amountVnd: 100,
      discountPercent: 101,
    })).toThrow(new RangeError("INVALID_RATE"));
  });
});
~~~

Nếu thay **Math.round** bằng **Math.floor**, case **5 VND giảm 50%** cho kết quả **2** thay vì **3**. Việc “chuẩn hóa giao diện” không cho phép âm thầm đổi cách làm tròn hoặc thay nguồn tiền trước/sau thuế. Cần test theo yêu cầu nghiệp vụ và đơn vị cụ thể.

## 8. Đồng bộ chữ ký nhưng không đồng bộ hành vi là một bẫy

Xét hai interface nhìn gần như giống nhau:

~~~ts
interface OptionalLookup {
  findById(id: string): Customer | null;
}

interface RequiredLookup {
  findById(id: string): Customer;
}
~~~

Nếu **RequiredLookup** ném **CUSTOMER_NOT_FOUND** khi thiếu, còn **OptionalLookup** trả null, gom cả hai dưới một interface **findById(id): Customer | null** có thể buộc caller chịu null dù trước đó được bảo đảm không có. Ngược lại, gom về **Customer** có thể làm mất trường hợp tìm không thấy bình thường.

**Hình dạng cùng tên không tự bảo đảm khả năng thay thế.** Với nguyên lý thay thế Liskov (*LSP*), một implementation không được làm mạnh hơn tiền điều kiện hoặc yếu hơn hậu điều kiện mà consumer của abstraction dựa vào.

### Phân biệt các contract gần giống

| Khía cạnh | Ví dụ khác biệt | Không nên tự làm khi refactor |
| --- | --- | --- |
| Vắng mặt | **null**, **undefined**, empty array, exception | Đổi sang một fallback chỉ vì dễ viết |
| Đồng bộ | **Customer** vs **Promise<Customer>** | Đổi chữ ký mà không đổi caller/handling |
| Stream/pagination | **listAll** vs **page(criteria, cursor)** | Trả một page như thể toàn bộ dữ liệu |
| Quyền | Chỉ thấy tenant hiện tại vs dữ liệu toàn hệ thống | Bỏ tham số tenant để đơn giản hóa |
| Cập nhật | **save** tạo mới vs upsert | Gộp thành một operation khi idempotency khác |
| Định dạng | Giá ở VND vs số cent của USD | Coi cả hai **number** là cùng đơn vị |
| Thời gian | Cache hiện tại vs snapshot lúc phát hành báo cáo | Chỉ đổi tên **getData** |
| Collection | Array mutable vs ReadonlyArray snapshot | Tự thay identity và khả năng cập nhật |
| Lỗi | **RangeError** vs domain error code | Thay tên lỗi hoặc nuốt exception trong adapter |

### Khác nhau về async không phải chi tiết cú pháp

~~~ts
// Trả ngay một giá trị đã có:
findCachedCustomer(id: string): Customer | null

// Có thể thực hiện I/O và bị từ chối:
fetchCustomer(id: string): Promise<Customer | null>
~~~

Một phương thức async có **Promise rejection, timeout, cancellation, retry** hoặc hành vi cache khác. Không nên coi chúng là cùng chữ ký chỉ vì **await fetchCustomer(id)** cuối cùng cũng cho một **Customer | null**.

## 9. Thống nhất interface ở ranh giới phù hợp

Một hệ thống nhiều tầng thường có các hợp đồng khác nhau theo vai trò:

~~~text
             HTTP / SDK / Batch consumer
                /             \
     Web adapter v1       Batch adapter v1
                \             /
                 v           v
               Canonical domain API
                        |
                        v
                  Repository/DB
~~~

Không nhất thiết đổi tên mọi endpoint, wire field hoặc package ngay khi nội bộ chọn tên chuẩn. Thường hiệu quả hơn khi:

1. **Đặt một tên/kiểu chuẩn ở boundary có chủ sở hữu rõ**, ví dụ **findById(customerId)** trong domain/application query API.
2. **Adapter chuyển đổi tên, thứ tự và representation** tại biên web, batch hoặc integration.
3. **Giữ public API cũ** cho những consumer vẫn được hỗ trợ.
4. **Chuyển dần code mới sang API chuẩn**, để các quy tắc không còn bị nhân bản.
5. **Chỉ gỡ adapter sau khi xác minh** đã hết phạm vi hỗ trợ; không dùng “Find References: 0” trong một repository làm bằng chứng tuyệt đối.

### 9.1. Không tạo một God Interface

~~~ts
interface EverythingCustomerApi {
  findById(id: string): Customer | null;
  fetchFromNetwork(id: string): Promise<Customer | null>;
  save(customer: Customer): Promise<void>;
  deleteById(id: string): Promise<void>;
  exportCsv(): Promise<string>;
  // ... hàng chục khả năng không cùng trách nhiệm
}
~~~

Tất cả method dùng từ **Customer** không có nghĩa phải cùng một interface. Nếu consumer chỉ cần tra ID, một kiểu nhỏ:

~~~ts
type CustomerLookup = {
  findById(customerId: string): Customer | null;
};
~~~

có thể đủ. Với TypeScript, kiểu cấu trúc nhỏ cho phép nhận đối tượng có nhiều method mà không buộc caller phụ thuộc toàn bộ API. Đừng chữa **Inconsistent Interfaces** bằng **Large Class** hoặc **Premature Generalization**.

### 9.2. Không tạo sự phụ thuộc vòng qua adapter

Một adapter legacy nên gọi API chuẩn theo một chiều. Nếu API chuẩn lại gọi ngược một adapter cụ thể để làm validation, lớp phụ thuộc có thể bị đảo và tạo vòng. Hãy đặt quy tắc chung tại **nguồn sở hữu**, còn phần khác biệt có chủ đích ở biên.

## 10. Rename Method và Change Function Declaration có những rủi ro nào?

Các kỹ thuật như **Rename Method**, **Change Function Declaration** (đổi danh sách tham số), **Introduce Parameter Object**, **Extract Function**, **Extract Interface** và **Adapter** có thể kết hợp, nhưng mức rủi ro khác nhau.

| Kỹ thuật | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Rename Method** | Hai method cùng nghĩa nhưng khác tên vô lý; tên chuẩn đã được thống nhất | API public, dynamic invocation, reflection, config, serialization |
| **Change Function Declaration** | Thứ tự/thành phần tham số thiếu rõ ràng | Callers positional, default args, overload, null/undefined |
| **Introduce Parameter Object** | Nhiều tham số cùng kiểu dễ đảo hoặc tạo nhóm có ý nghĩa | Tạo object vô nghĩa, thay mặc định, mutability |
| **Extract Function** | Validation hoặc phép tính trùng chính sách | Khác nghĩa ngầm, side effect, thứ tự đánh giá |
| **Extract Interface / consumer-specific type** | Caller cần một tập khả năng nhỏ giống nhau | Tạo interface quá rộng, các implementation không cùng hợp đồng |
| **Adapter / Facade** | Phải giữ API cũ trong khi nội bộ chuẩn hóa | Tầng trung gian mới, lỗi chuyển đổi và giữ đồng bộ phiên bản |
| **Move Method** | Hành vi thật sự thuộc một chủ sở hữu khác | I/O, transaction, ownership và dependency vòng |
| **Giữ nguyên** | Tên/chữ ký khác vì hợp đồng khác thật | Đừng đặt tên chuẩn gây hiểu lầm |

**Không có kỹ thuật nào bảo đảm đúng chỉ vì IDE hỗ trợ refactor tự động.** Công cụ có thể đổi tham chiếu tĩnh nhưng bỏ sót consumer động, JavaScript caller, plugin, file cấu hình hoặc package đã phát hành.

## 11. Những chi tiết dễ gây sai sau khi đổi chữ ký

### 11.1. Tham số tùy chọn và giá trị mặc định

~~~ts
function listOrders(limit = 20): string[] {
  // ...
  return [];
}
~~~

Trong JavaScript, **listOrders()** và **listOrders(undefined)** sử dụng default **20**, còn **listOrders(null as any)** không tự dùng default. Nếu đổi API sang **listOrders({ limit }: Options)**, cần xử lý việc không có options và việc **limit** thiếu **theo đúng hợp đồng**. Không tự cho null, 0 và undefined cùng nghĩa.

### 11.2. Thứ tự validation

Nếu hàm cũ kiểm tra **amount** trước **discountPercent**, một refactor chuyển sang parser object có thể kiểm tra rate trước hoặc gộp lỗi. Khi đầu vào có hai lỗi, caller có thể nhận một exception khác. Có thể thay hợp đồng validation nếu có chủ đích, nhưng không gọi đó là refactoring hoàn toàn bảo toàn hành vi.

### 11.3. Kiểu số và đơn vị

~~~ts
type MoneyInput = Readonly<{
  amountVnd: number;
  discountPercent: number;
}>;
~~~

Tên property giúp rõ ngữ nghĩa nhưng **không** bảo đảm runtime không nhận USD hay rate 0,2 thay vì 20. Nếu nguy cơ lớn, cân nhắc Value Object/opaque type và validation ở boundary. Tuy nhiên, không tạo một lớp bao cho mọi **number** nếu không có bất biến hoặc rủi ro cần bảo vệ.

### 11.4. Error và cách trả kết quả

Hai API cùng trả **boolean** nhưng một bên có nghĩa “thao tác thành công”, bên kia có nghĩa “đối tượng tồn tại”, không thể đồng nhất. Tương tự, **null** có thể chỉ “không tìm thấy” hoặc “chưa xử lý” theo từng context. Ghi rõ tên và trạng thái trước khi đổi.

### 11.5. Object identity và snapshot

Một hàm trước đây trả **cùng object Customer** từ cache. Nếu interface mới tạo **{...customer}** để “chuẩn hóa DTO”, so sánh bằng giá trị có thể giống nhưng caller dùng **===**, WeakMap hoặc observer sẽ thấy khác. Bản clone cũng có thể là shallow copy nên không tự tạo immutable data.

### 11.6. Runtime/public surface

Đổi **loadCustomer** thành **findById** và xóa method cũ có thể phá lời gọi từ JavaScript, import/export, reflection, dependency injection container, template hoặc schema phát hành. Các công cụ type-check một repository không tự chứng minh toàn bộ consumer bên ngoài đã đổi.

## 12. Phân biệt code smell với khác biệt theo bounded context

Khi cùng từ **Account**, **Customer** hoặc **Order** xuất hiện ở nhiều module, không nên mặc định chúng cùng mô hình và cùng hợp đồng.

| Bối cảnh | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Bán hàng** | Customer là đối tượng mua hàng | Dùng thuật ngữ của bán hàng |
| **Hóa đơn** | Bill-to party là chủ thể nhận hóa đơn | Không ép đồng nghĩa với Customer nếu quy định khác |
| **Thanh toán** | Payer có thể là bên thứ ba | Không tự đổi thành CustomerId |
| **Vận chuyển** | Recipient là người nhận hàng | Có thể khác người mua |

Nếu các khái niệm khác nhau, **Anti-Corruption Layer/Adapter** là nơi dịch giữa hai mô hình theo quy tắc rõ. Không tạo một **UniversalParty** với hàng chục cờ và field rỗng chỉ để làm mọi API trông giống nhau.

Tính nhất quán cần được đánh giá **trong ranh giới cùng ngữ nghĩa**, không phải áp một tên chung lên toàn doanh nghiệp bất kể context.

## 13. Điều tra và đo mức thiếu thống nhất

Các công cụ tìm kiếm có thể hỗ trợ lập danh sách ứng viên. Ví dụ lệnh minh họa cho codebase TypeScript, **không phải kết quả đã chạy**:

~~~bash
rg -n "loadCustomer|lookupCustomer|getByCustomerId|findById" src
rg -n "discountPercent|amountVnd|netPrice|discountedAmount" src
rg -n "Promise<|ReadonlyMap<|Customer" src
rg -n "EMPTY_CUSTOMER_ID|INVALID_AMOUNT|INVALID_RATE" src
~~~

Tìm kiếm literal và chữ ký chỉ tạo ứng viên; không thể tự chứng minh hai method dùng cùng **ID**, cùng quyền, cache và lỗi. Cần đọc contract, caller, lịch sử commit, test và dữ liệu vận hành.

### Ma trận API để đối chiếu

| API | Khái niệm | Tham số | Kết quả | Không có dữ liệu | Lỗi | Side effect |
| --- | --- | --- | --- | --- | --- | --- |
| Web **loadCustomer** | Lookup theo customerId | **(customerId)** | Customer | null | EMPTY_CUSTOMER_ID | Không |
| Batch **getByCustomerId** | Lookup theo customerId | **(id)** | Customer | null | EMPTY_CUSTOMER_ID | Không |
| **requireCustomer** | Bắt buộc phải có Customer | **(id)** | Customer | Ném NOT_FOUND | EMPTY_ID/NOT_FOUND | Có thể không |
| **fetchCustomerRemote** | Tra từ API khác | **(id)** | Promise | Có thể null | Network/timeout | I/O |

**Hai hàng đầu** có căn cứ để thống nhất ở một tầng chung theo hợp đồng ví dụ. **Hai hàng sau** cần được phân biệt hoặc chuyển qua adapter có chính sách lỗi/thời gian riêng.

### Chỉ số có ích

| Bằng chứng hoặc chỉ số | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số tên API cho cùng một thao tác đã xác minh | Chi phí học và nguy cơ gọi nhầm | Các tên khác đôi khi thể hiện trách nhiệm khác |
| Số phép chuyển đổi tham số lặp lại | Có thể cần canonical signature | Adapter ở boundary bên ngoài là cần thiết |
| Số bug do nhầm thứ tự/đơn vị | Rủi ro trực tiếp của chữ ký | Cần test và phân loại nguồn lỗi |
| Số lần sửa cùng quy tắc trong nhiều service | Dấu hiệu Duplicate Code/Shotgun Surgery | Các chính sách độc lập có thể giống tạm thời |
| Số consumer còn dùng API legacy | Cơ sở lập migration | Telemetry có thể bỏ sót job chạy hiếm hoặc ứng dụng offline |
| Độ khó xây fake test | Interface có thể rộng/thiếu nhất quán | Có thể do logic I/O phức tạp hợp lệ |
| Thời gian review thay đổi tương đương | Hiệu quả bảo trì | Bị ảnh hưởng bởi người review, phạm vi và tính năng |
| Tỷ lệ lỗi contract/integration sau deploy | Hiệu quả thay đổi | Không có lỗi được báo không chứng minh mọi consumer tương thích |

**Không tối ưu KPI “100% method có cùng tên”**. Mục tiêu là caller dự đoán được hành vi, phụ thuộc vào những khái niệm đúng và ít cần các phép dịch không có lý do.

## 14. Quy trình refactoring an toàn theo từng bước

### Bước 1 — Mô tả vấn đề cụ thể

Ví dụ: “Web và batch cùng tra Customer theo ID nhưng dùng hai tên khác và nhân bản validation; khi thay quy tắc ID, hai nơi dễ lệch.” Tránh nhận định mơ hồ “interface chưa đẹp”.

### Bước 2 — Chọn phạm vi thuật ngữ và owner

Xác định đó là **cùng bounded context** hay hai khái niệm khác nhau. Hỏi chủ sở hữu nghiệp vụ, kiểm tra tài liệu API, test và dữ liệu thực. Đừng coi tên **code**, **id**, **key** luôn đồng nghĩa.

### Bước 3 — Lập contract matrix cho từng API

Ghi tên, tham số, đơn vị, validation, kết quả, null/error, side effect, sync/async, object identity, tenant và quyền. Đối chiếu trường hợp biên, không chỉ happy path.

### Bước 4 — Đặt giả thuyết có thể bác bỏ

Giả thuyết: **loadCustomer** và **getByCustomerId** là cùng lookup, có thể chung một implementation. Phản chứng có thể là một bên lấy dữ liệu mới từ mạng, bên kia lấy cache hoặc một bên được lọc theo tenant. Nếu phản chứng đúng, không được gộp mù quáng.

### Bước 5 — Viết baseline/contract tests

Test giá trị tồn tại, không tồn tại, input sai, thứ tự validation, identity, số lần truy cập, và các caller public. Với tính tiền, test thứ tự tham số cùng kiểu và ranh giới làm tròn. Với I/O, cần kiểm tra retry, timeout, side effect và độ mới dữ liệu.

### Bước 6 — Định nghĩa giao diện chuẩn nhỏ nhất

Chọn tên diễn đạt đúng nghĩa, kiểu tham số có đơn vị rõ và khả năng chung thực sự cần. Có thể là một hàm, class, interface nhỏ hoặc Parameter Object; không bắt buộc tạo factory/plugin registry.

### Bước 7 — Giữ adapter tương thích ở biên cũ

Giữ tên, chữ ký, lỗi và kết quả của API public cũ; chuyển phần thực thi về implementation chuẩn. Không buộc mọi consumer đổi cùng lúc. Nếu API cũ có default/overload hoặc side effect đặc biệt, adapter phải tái tạo đúng hợp đồng ấy.

### Bước 8 — Chuyển caller từng nhóm

Ưu tiên code mới hoặc nội bộ, theo dõi nơi còn dùng API cũ. Với SDK/endpoint/event đã công bố, áp dụng deprecation, versioning và kế hoạch migration có căn cứ. Kiểm tra công cụ build/type-check cho cả consumer hỗ trợ khi có quyền.

### Bước 9 — Soát diff và kiểm thử sau mỗi bước

Xác nhận không có sự thay đổi **name mapping**, **argument order**, **null/error**, **rounding**, **identity**, **async**, **authorization** hoặc side effect ngoài dự kiến. Tách mọi thay đổi nghiệp vụ thành hạng mục khác với refactoring thuần.

### Bước 10 — Đánh giá hiệu quả

Quy tắc có thật sự được định nghĩa ở một nơi? Consumer mới có ít điều ngoại lệ phải nhớ hơn? Số adapter có được giới hạn ở boundary thích hợp? Có vô tình tạo **Middle Man, Large Class hoặc Premature Generalization** không?

~~~text
        Hai API trông không thống nhất
                     |
                     v
         Có cùng ngữ nghĩa sử dụng?
                /          \
              Chưa          Có bằng chứng
               |                 |
        Giữ phân biệt       Ghi contract chung
        / đặt tên rõ               |
                                  v
                        Chọn chữ ký chuẩn nhỏ
                                  |
                                  v
                      Giữ API cũ bằng adapter
                                  |
                                  v
                    Test + migration + đo rủi ro
~~~

## 15. Liên hệ với các code smell trong module

| Code smell | Quan hệ với giao diện thiếu thống nhất | Điều cần tránh |
| --- | --- | --- |
| **Long Method** | Một hàm dài phải chuyển đổi nhiều loại ID, tham số và kết quả giữa các API | Chỉ đổi tên method mà không tách điều phối và validation |
| **Large Class** | Một **UniversalService** chứa nhiều API vì muốn thống nhất tất cả | Gom những trách nhiệm độc lập vào một God Interface |
| **Duplicate Code** | Cùng validation hoặc phép tính bị chép ở service có tên khác nhau | Gom hai chính sách chỉ tình cờ giống |
| **Feature Envy** | Consumer truy cập và tự chuẩn hóa nhiều field của object khác | Tạo accessor hàng loạt thay vì chọn đúng owner |
| **Shotgun Surgery** | Đổi một thuật ngữ/chữ ký kéo theo sửa nhiều controller, adapter và test | Xóa API public trước khi có migration |

**Inconsistent Interfaces** cũng có thể liên quan tới **Inappropriate Intimacy** khi caller biết quá nhiều cấu trúc nội bộ, và **Speculative Generality** khi nhóm vội dựng một generic interface cho các thao tác chưa cùng nghĩa. Không dùng một pattern làm mục tiêu; điều cần cải thiện là **khả năng dự đoán và thay đổi an toàn**.

## 16. Sai lầm thường gặp

**Đổi mọi method thành get().** Cùng một tên che khác biệt **find/require**, **read/write** và **cache/fresh**. Ngôn ngữ nhất quán phải làm ý nghĩa rõ hơn.

**Đồng nhất kiểu number với cùng đơn vị.** VND, USD, cent, phần trăm và tỷ lệ 0–1 có thể cùng kiểu TypeScript nhưng không cùng nghĩa.

**Đổi thứ tự tham số của API public trong cùng PR.** Một số caller tiếp tục truyền theo thứ tự cũ, nhất là khi cả hai tham số cùng kiểu và compiler không bắt lỗi.

**Chỉ cập nhật import/callsite tĩnh.** Plugin, JavaScript consumer, reflection, cấu hình, JSON field hoặc SDK cũ có thể vẫn gọi tên trước đó.

**Nuốt lỗi để hợp đồng trông giống nhau.** Chuyển **NOT_FOUND** thành **null** hoặc biến lỗi mạng thành danh sách trống có thể che sự cố thật.

**Đổi sync sang async mà không xem consumer.** Promise, timeout, cancellation, rejection và thứ tự side effect làm khác hợp đồng.

**Thêm default mới khi đổi sang options object.** **undefined**, **null**, **0** và tham số bị bỏ không nhất thiết có cùng ý nghĩa.

**Thay object tham chiếu bằng clone.** Kết quả có cùng dữ liệu nhưng mất identity, khả năng mutation hoặc caching contract.

**Tạo nhiều lớp trung gian chỉ để thống nhất tên.** Nếu hai nhánh chỉ cần một helper private, factory hoặc registry có thể là độ phức tạp thừa.

**Hợp nhất bounded context khác nhau.** **Recipient**, **Customer** và **Payer** không tự cùng một vai trò, dù đều liên quan một người hoặc doanh nghiệp.

**Xóa adapter ngay khi unit test mới xanh.** Consumer ngoài repository và version cũ cần contract test, thống kê sử dụng và kế hoạch tương thích.

**Đo độ thống nhất bằng số tên method giống nhau.** Việc phải ghi nhớ nhiều quy tắc ngoại lệ hoặc xử lý lỗi sai có thể tăng dù tên đã giống nhau.

## 17. Tình huống luyện tập

### Tình huống A — Hai tên, cùng lookup

Trong một module nội bộ, **resolveCustomerById(id)** và **findCustomer(id)** cùng truy vấn một map, cùng trả **Customer | null** và cùng ném **EMPTY_ID** khi chuỗi rỗng. Không có I/O hoặc quyền khác nhau.

**Câu hỏi:** Có thể thống nhất ở đâu mà không phá caller cũ?

**Gợi ý:** Ghi contract, đưa validation/lookup về một hàm hoặc service nhỏ có tên chuẩn, giữ wrapper theo chữ ký cũ trong thời gian tương thích. Test cả hai wrapper và API chuẩn, nhất là null, lỗi và object identity.

### Tình huống B — Hai hàm chỉ giống tên

**findCustomer(id)** trả null khi không thấy. **getCustomer(id)** ném **CUSTOMER_NOT_FOUND**. Reviewer yêu cầu cả hai tên **findById** và cùng return type.

**Câu hỏi:** Vì sao ép thống nhất có thể gây lỗi?

**Gợi ý:** Hai contract xử lý vắng mặt khác nhau. Giữ hai operation phân biệt hoặc dùng chung private lookup nhưng public API khác. Không âm thầm đổi null thành exception hay ngược lại.

### Tình huống C — Đảo hai tham số number

UI gọi **quoteShipping(weightGrams, distanceKm)**; batch gọi **shippingQuote(distanceKm, weightGrams)**. Cả hai tham số là số, một số trường hợp vẫn cho kết quả hợp lệ khi đảo.

**Câu hỏi:** Làm thế nào giảm rủi ro cho code mới mà không làm hỏng caller cũ?

**Gợi ý:** Xác minh công thức và đơn vị; cân nhắc **ShippingQuoteInput { weightGrams, distanceKm }** cho API chuẩn, wrapper cũ ánh xạ đúng thứ tự. Test với hai giá trị khác nhau để phát hiện đảo và kiểm tra đơn vị/giới hạn.

### Tình huống D — Cùng ID nhưng khác tenant

API web tra khách hàng theo **(tenantId, customerId)**, còn batch tra theo **customerId** từ dữ liệu tenant đã khóa trong job. Nhóm muốn xóa tenantId vì cả hai cùng tìm customer.

**Câu hỏi:** Điều gì chưa được chứng minh?

**Gợi ý:** Phạm vi tenant và quyền truy cập có thể khác. Phải xác minh nguồn context, isolation và hợp đồng bảo mật trước khi chuẩn hóa. Có thể giữ tenant tường minh ở boundary, không đánh đổi phân cách dữ liệu để giảm tham số.

### Tình huống E — Sync và async

Một lookup nội bộ trả **Customer | null** từ cache; API tích hợp trả **Promise<Customer | null>** từ đối tác, có retry và timeout.

**Câu hỏi:** Có nên dùng chung một interface không?

**Gợi ý:** Không đủ căn cứ. Khác thời gian, lỗi, I/O và nhất quán dữ liệu; nếu xây abstraction chung, phải định nghĩa hợp đồng async rõ hoặc dùng adapter riêng, không coi chúng như hai implementation hoán đổi trực tiếp.

### Tình huống F — Đồng bộ tên làm mất lỗi

Hai hàm tính phí có cùng công thức, nhưng một hàm ném **RangeError** với amount âm, hàm kia ngầm coi amount âm bằng 0 theo yêu cầu legacy.

**Câu hỏi:** Có thể thay hai hàm bằng một helper không?

**Gợi ý:** Phần công thức có thể được chia sẻ sau khi xác minh, nhưng validation/fallback public đang khác. Giữ sự khác biệt trong adapter hoặc quyết định thay đổi hợp đồng có chủ đích; không gọi hai phương thức hoàn toàn tương đương khi chưa thống nhất nghiệp vụ.

### Tình huống G — Public API đã phát hành

Một SDK công bố **loadCustomer** và đối tác gọi qua JavaScript. Code nội bộ đã đổi hết sang **findById**, IDE báo không còn references đến **loadCustomer**.

**Câu hỏi:** Có thể xóa ngay method cũ không?

**Gợi ý:** Không. Nơi dùng bên ngoài repository không xuất hiện trong Find References. Cần kiểm tra phạm vi hỗ trợ, version, tài liệu, telemetry khi có, deprecation và contract test ở biên SDK.

### Tình huống H — Sự thống nhất làm phình service

Để “mỗi entity có một interface”, nhóm tạo **GenericEntityManager** chứa find, create, pay, cancel, export, retry cho nhiều domain object.

**Câu hỏi:** Có phải thiết kế đã nhất quán hơn?

**Gợi ý:** Tên có thể đồng bộ nhưng trách nhiệm bị trộn, tạo **Large Class/Premature Generalization**. Hãy đặt interface theo khả năng/hợp đồng có thật, chọn bounded context và consumer cụ thể, không ép mọi domain vào một khuôn.

## 18. Checklist trước khi thống nhất thuật ngữ và chữ ký

1. **Vấn đề thật:** Có bug, tải nhận thức hoặc thay đổi phân tán do hai API cùng nghĩa nhưng khác cách gọi không?
2. **Khái niệm:** Hai tên đại diện cho cùng thực thể/operation trong cùng bounded context hay chỉ giống từ?
3. **Đầu vào:** ID, đơn vị, tiền điều kiện, default, thứ tự và validation có thật sự tương đương?
4. **Đầu ra:** Kiểu trả về, null/undefined, thứ tự collection, mutability và identity có giữ?
5. **Lỗi:** Điều kiện không tìm thấy, loại exception, message và thứ tự kiểm tra có giống?
6. **Tác dụng phụ:** I/O, cache, event, audit, retry, transaction và số lần gọi có khác?
7. **Đồng bộ:** API sync/async và lifetime/cancellation có cùng hợp đồng?
8. **Quyền và phạm vi:** Tenant, authorization, dữ liệu mới/cũ và mức consistency có được giữ?
9. **Tên chuẩn:** Tên mô tả ý nghĩa thực, đơn vị và trường hợp vắng mặt không?
10. **Kỹ thuật nhỏ nhất:** Rename Method, helper chung, Parameter Object, Extract Interface hay Adapter nào đủ?
11. **Tương thích:** Constructor, chữ ký, import/export, reflection, SDK, plugin, JSON hoặc config nào còn consumer cũ?
12. **Test:** Có test baseline, giá trị biên, thứ tự tham số cùng kiểu, lỗi, identity và integration khi cần?
13. **Kế hoạch chuyển đổi:** API cũ có được giữ với wrapper, deprecation/versioning và điều kiện gỡ bỏ rõ?
14. **Coupling:** Có tạo God Interface, tầng factory thừa hoặc vòng phụ thuộc mới không?
15. **Bằng chứng:** Quyết định dựa trên đặc tả, test, chủ sở hữu và lịch sử thay đổi, không chỉ kiểu dữ liệu giống nhau?

## Ghi nhớ

- **Inconsistent Interfaces là vấn đề khi các API cùng nghĩa lại khác tên, chữ ký hoặc cách dùng một cách không có lý do**; không phải mọi API khác nhau đều phải thống nhất.
- **Tương thích phải được kiểm chứng ở ngữ nghĩa và hợp đồng có thể quan sát**, gồm đầu vào, kết quả, lỗi, side effect, đồng bộ, identity và phạm vi quyền.
- **Đặt một giao diện chuẩn nhỏ, giữ adapter cho caller cũ**, rồi chuyển dần; đổi tên hoặc thứ tự tham số public ngay có thể phá tương thích dù type-check vẫn xanh.
- **Tên và kiểu rõ ngữ nghĩa giảm nhầm lẫn**, đặc biệt với nhiều tham số cùng kiểu, đơn vị tiền và tỷ lệ; nhưng không thay thế validation runtime hoặc hiểu biết bounded context.
- **Chọn refactoring theo ngữ cảnh, test và bằng chứng bảo trì**: cần tránh cả sự thiếu nhất quán không cần thiết lẫn việc áp một abstraction chung cho những hành vi vốn khác nhau.
