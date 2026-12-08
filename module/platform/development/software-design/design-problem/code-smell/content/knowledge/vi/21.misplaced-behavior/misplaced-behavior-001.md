# Nhận diện hàm quan tâm dữ liệu của lớp khác quá mức (Feature Envy)

Trong một luồng đổi điểm thưởng, `RedemptionApplicationService` liên tục đọc `account.active`, `account.suspended`, `account.tier` và `account.points`, rồi trực tiếp gán lại `account.points`. Trong khi đó, `LoyaltyAccount` chỉ lưu dữ liệu và không bảo vệ được việc đổi điểm. Mỗi lần quy tắc đổi điểm thay đổi, người bảo trì phải tìm ở service, batch job và API handler để đảm bảo không có luồng nào bỏ quên kiểm tra trạng thái.

Đây là một ví dụ đáng điều tra của **Feature Envy**: một hàm có vẻ **quan tâm quá mức đến dữ liệu hoặc hành vi của một đối tượng khác**, trong khi phần quyết định có thể thuộc về đối tượng đang nắm dữ liệu và bất biến đó. Tuy nhiên, việc một hàm đọc nhiều field của đối tượng khác **chưa đủ chứng minh** nó đặt sai chỗ. Một serializer phải đọc dữ liệu để tạo JSON, một policy giảm giá có thể cần thông tin của khách hàng và chương trình, và một application service có trách nhiệm điều phối nhiều collaborator. Chuyển tất cả các hàm này vào entity chỉ vì chúng “đọc nhiều field” có thể khiến thiết kế tệ hơn.

Bài thuộc chương **Hành vi đặt sai chỗ** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** để phát hiện rủi ro về trách nhiệm và khả năng bảo trì, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp thay vì sửa máy móc. Trọng tâm của bài là **tìm đúng chủ sở hữu của hành vi**: hàm nào đang hỏi quá nhiều về dữ liệu của lớp khác, vì sao đó là vấn đề, và bằng chứng nào biện minh cho việc chuyển phương thức.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết những dấu hiệu của Feature Envy qua **chuỗi truy cập field, điều kiện nghiệp vụ và nơi thay đổi trạng thái**.
2. Phân biệt **số lượng truy cập dữ liệu** với **quyền sở hữu quyết định và bất biến**; không kết luận chỉ bằng phép đếm getter.
3. Xác định nơi phù hợp của hành vi: **entity, value object, domain policy, application service hay adapter**.
4. Áp dụng **Move Method**, **Extract Function**, **Encapsulate Field** hoặc tách policy đúng phạm vi, thay vì dồn mọi logic vào một class.
5. Bảo toàn **hành vi, exception, side effect, transaction, API và dữ liệu lưu trữ** khi đưa hành vi về đúng nơi.
6. Dùng **test trường hợp biên, kiểm chứng lịch sử thay đổi và quan sát coupling** để giải thích một quyết định refactoring.

## 1. Feature Envy không chỉ là “đọc nhiều thuộc tính”

Một phương thức có **Feature Envy** khi phần lớn logic của nó tập trung vào việc khai thác dữ liệu hoặc thực hiện quyết định vốn gắn chặt với một đối tượng khác, khiến trách nhiệm bị đặt ở nơi **ít có quyền sở hữu** hơn. Hậu quả có thể là quy tắc phân tán, đối tượng dữ liệu dễ bị sửa sai và thay đổi nghiệp vụ phải lan qua nhiều nơi.

~~~typescript
function hasEnoughPoints(
  account: LoyaltyAccount,
  requiredPoints: number
): boolean {
  return (
    account.active &&
    !account.suspended &&
    account.points >= requiredPoints
  );
}
~~~

Đoạn này là một **ứng viên để xem xét**, chưa phải phán quyết. Nếu đây là một bất biến của chính `LoyaltyAccount` được nhiều nơi dùng, để nó nằm ngoài có thể tạo Feature Envy. Nhưng nếu điều kiện chỉ dành cho một chiến dịch marketing, ngoài `active` và `points` còn phụ thuộc thời điểm, kênh bán, tenant hoặc budget chiến dịch, hành vi có thể thuộc **chính sách chiến dịch**. Không thể quyết định chỉ vì thấy ba lần dấu chấm.

### 1.1. Các tín hiệu quan sát được

| Tín hiệu | Vì sao cần điều tra? | Điều phải xác minh |
| --- | --- | --- |
| Hàm đọc nhiều field/getter của một đối tượng ngoài | Nó có thể đang biết cấu trúc nội bộ nhiều hơn mức cần thiết | Dữ liệu đang phục vụ một **quy tắc của đối tượng** hay phép biến đổi ở biên? |
| Hàm gọi một chuỗi `order.customer.membership.points` ở nhiều chỗ | Rủi ro coupling vào cấu trúc dữ liệu sâu | Có thể yêu cầu đối tượng gần nhất cung cấp hành vi có nghĩa không? |
| Hàm ngoài tự kiểm tra rồi gán nhiều field của entity | Invariant dễ bị bỏ qua ở luồng khác | Ai sở hữu chuyển trạng thái và ai được phép thực hiện nó? |
| Cùng một nhóm field được đọc trong nhiều service | Có khả năng lặp lại một quy tắc hoặc decision | Các service có dùng **cùng một hợp đồng** không? |
| Field của đối tượng khác thay đổi làm nhiều service phải sửa | Hành vi có thể nằm xa dữ liệu mà nó thuộc về | Có thể Move Method giảm coupling hay chỉ chuyển phụ thuộc? |
| Phương thức dùng nhiều dữ liệu của collaborator hơn `this` | Có thể không ở đúng class | Nó có vai trò **orchestrator, policy, mapper** hợp lệ không? |

Không có ngưỡng “đọc trên ba field là smell”. Một method truy cập một field nhưng **viết lại quy tắc phân quyền** ở sai nơi có thể nguy hiểm hơn một serializer đọc mười lăm field theo API contract.

### 1.2. Câu hỏi gốc: hành vi thay đổi cùng ai?

Thử hỏi:

> Nếu quy tắc của đối tượng X thay đổi, hàm này có **bắt buộc** đổi theo không? Nếu đổi theo, tại sao quyết định ấy lại không nằm gần nơi X bảo vệ dữ liệu?

Câu hỏi giúp tìm **lý do thay đổi** và **nguồn sự thật**. Nó không phải mệnh lệnh phải đưa mọi method về X. Một chính sách có thể cần dữ liệu từ **nhiều đối tượng** và do một nhóm khác quản lý; khi đó một domain policy/service có thể là chủ sở hữu thích hợp hơn bất kỳ entity nào.

## 2. Phân biệt “ask” để thao tác với “tell” để giao trách nhiệm

Một mã nguồn bị Feature Envy thường có luồng:

1. Lấy dữ liệu thô từ đối tượng A.
2. Dùng chuỗi `if` để quyết định trạng thái của A.
3. Ghi trở lại các field của A.

~~~typescript
// Nơi ngoài Account tự quyết định và ghi trạng thái.
if (account.active && !account.suspended) {
  if (account.points >= pointsToRedeem) {
    account.points -= pointsToRedeem;
  }
}
~~~

Một thiết kế hướng đối tượng có thể giao cho object sở hữu state nhận **mệnh lệnh có ý nghĩa**:

~~~typescript
// Ý tưởng sau khi đã xác minh quy tắc do Account sở hữu.
const remainingPoints = account.redeemPoints(pointsToRedeem);
~~~

Đây là tinh thần **Tell, Don't Ask**: thay vì đọc mọi chi tiết rồi tự quyết định, hãy yêu cầu đối tượng thực hiện hành vi mà nó chịu trách nhiệm. Tuy nhiên, nguyên tắc này **không cấm mọi getter**. Lớp báo cáo cần đọc dữ liệu để hiển thị; adapter HTTP cần chuyển dữ liệu sang JSON; chính sách liên miền cần một tập dữ liệu làm đầu vào. Điều quan trọng là **đâu là người ra quyết định về bất biến**, không phải cú pháp có dấu chấm.

### 2.1. “Tell” không có nghĩa giấu tất cả thông tin

`account.redeemPoints()` có nghĩa khi account sở hữu số điểm và chuyển trạng thái. Ngược lại, tạo `customer.buildEveryMarketingEmail()` chỉ để giảm số lần marketing service đọc `customer.name` và `customer.locale` có thể kéo **định dạng email** vào model khách hàng. Khi đó entity phải phụ thuộc template, ngôn ngữ và quy trình gửi mail, dễ thành **Large Class**.

Một thiết kế tốt cần cân bằng:

- **Đóng gói invariant và quy tắc thuộc entity.**
- **Giữ policy độc lập ở nơi có chủ sở hữu của nó.**
- **Để application service điều phối use case và IO.**
- **Để mapper/serializer quản lý hợp đồng dữ liệu của biên.**

## 3. Ví dụ xuyên suốt: đổi điểm thưởng do service ngoài kiểm soát

Giả sử hệ thống loyalty có quy tắc minh họa sau:

- Một tài khoản có `id`, hạng `STANDARD` hoặc `GOLD`, số điểm nguyên không âm, trạng thái `active` và `suspended`.
- Chỉ tài khoản **active** và **không bị suspended** được đổi điểm.
- Số điểm đổi phải là **số nguyên dương**, không vượt quá điểm hiện có.
- Trong ví dụ, tài khoản `STANDARD` **không được đổi trên 200 điểm trong một lần**, còn `GOLD` không có ngưỡng này.
- Khi đổi điểm thành công, điểm còn lại bằng điểm cũ trừ điểm đổi; khi thất bại, điểm không đổi.

Các quy tắc trên **chỉ là đặc tả minh họa**. Chúng được giả định là **bất biến của nghiệp vụ tài khoản loyalty**, được quản lý cùng model `LoyaltyAccount`. Trong hệ thống thực, nếu giới hạn 200 điểm thuộc một chương trình ưu đãi thay đổi theo từng chiến dịch, nó có thể phải ở policy độc lập thay vì entity. Chúng ta sẽ đối chiếu hai cách ở mục 7.

### 3.1. Trước refactoring: Account là Data Class, Service thao tác chi tiết

~~~typescript
type MembershipTier = "STANDARD" | "GOLD";

class LoyaltyAccount {
  constructor(
    readonly id: string,
    public tier: MembershipTier,
    public active: boolean,
    public suspended: boolean,
    public points: number
  ) {}
}

interface AccountsPort {
  load(accountId: string): Promise<LoyaltyAccount | null>;
  save(account: LoyaltyAccount): Promise<void>;
}

class RedemptionApplicationService {
  constructor(private readonly accounts: AccountsPort) {}

  async redeem(
    accountId: string,
    pointsToRedeem: number
  ): Promise<number> {
    const account = await this.accounts.load(accountId);
    if (account === null) {
      throw new Error("Account not found");
    }

    if (
      !Number.isSafeInteger(pointsToRedeem) ||
      pointsToRedeem <= 0
    ) {
      throw new Error("Invalid redemption points");
    }
    if (!account.active || account.suspended) {
      throw new Error("Account is not eligible to redeem");
    }
    if (
      account.tier === "STANDARD" &&
      pointsToRedeem > 200
    ) {
      throw new Error("Standard redemption limit exceeded");
    }
    if (account.points < pointsToRedeem) {
      throw new Error("Insufficient points");
    }

    account.points -= pointsToRedeem;
    await this.accounts.save(account);
    return account.points;
  }
}
~~~

Ở đây, `RedemptionApplicationService` có **hai loại trách nhiệm đang trộn lẫn**:

1. **Điều phối use case:** tìm tài khoản theo ID, xử lý không tìm thấy, yêu cầu lưu kết quả.
2. **Quy tắc của tài khoản:** điểm đổi hợp lệ hay không, tài khoản có được đổi không, giới hạn theo hạng, và cập nhật số điểm.

Phần thứ hai liên tục đọc/ghi state của `LoyaltyAccount` và có thể xuất hiện lại trong batch job hoặc API quản trị. `LoyaltyAccount` không tự bảo vệ bất biến; caller khác vẫn có thể gán `account.points = -100` mà không thông qua `redeem()`.

Đây là một **nghi vấn Feature Envy mạnh** vì hàm ngoài vừa đọc nhiều field, vừa quyết định invariant và thực hiện state transition của đối tượng khác.

### 3.2. Phân tích nơi sở hữu từng bước

| Bước trong `redeem()` | Dữ liệu liên quan | Chủ sở hữu phù hợp trong ví dụ | Lý do |
| --- | --- | --- | --- |
| `accounts.load(accountId)` | Repository/IO | Application service | Entity không nên tự tìm mình trong database |
| Xử lý `Account not found` | Kết quả truy vấn | Application service | Đây là lỗi điều phối use case |
| Kiểm tra số điểm đổi nguyên dương | Input của thao tác đổi điểm | Entity hoặc policy/validation đã thống nhất | Gắn chặt với hành vi `redeemPoints` |
| Kiểm tra `active/suspended` | Trạng thái của account | Entity | Là bất biến khi đổi điểm theo ví dụ |
| Hạn mức STANDARD 200 | Hạng và quy tắc đổi điểm | Entity **nếu** là bất biến tài khoản | Cần xác minh chủ sở hữu nghiệp vụ |
| Kiểm tra số dư đủ điểm | `account.points` | Entity | Đối tượng nắm số dư |
| Trừ điểm | `account.points` | Entity | State transition cần được đóng gói |
| `accounts.save(account)` | Persistence/transaction | Application service và repository | Hành vi IO không thuộc bản thân account |

**Không chuyển cả method `redeem()` cùng lời gọi database vào account.** Hướng phù hợp là đưa **quy tắc đổi điểm** vào entity, còn phần tải/lưu/transaction vẫn ở application service.

## 4. Sau refactoring: Account sở hữu việc đổi điểm

Đầu tiên xác định một **snapshot nội bộ** để adapter lưu trữ có thể tái tạo trạng thái mà không cần public setter:

~~~typescript
type LoyaltyAccountSnapshot = Readonly<{
  id: string;
  tier: MembershipTier;
  active: boolean;
  suspended: boolean;
  points: number;
}>;
~~~

### 4.1. Đóng gói hành vi ở đúng nơi

~~~typescript
class LoyaltyAccount {
  private constructor(
    readonly id: string,
    private _tier: MembershipTier,
    private _active: boolean,
    private _suspended: boolean,
    private _points: number
  ) {}

  static restore(snapshot: LoyaltyAccountSnapshot): LoyaltyAccount {
    if (snapshot.id.length === 0) {
      throw new Error("Account id is required");
    }
    if (
      snapshot.tier !== "STANDARD" &&
      snapshot.tier !== "GOLD"
    ) {
      throw new Error("Invalid membership tier");
    }
    if (
      typeof snapshot.active !== "boolean" ||
      typeof snapshot.suspended !== "boolean"
    ) {
      throw new Error("Invalid account status");
    }
    if (
      !Number.isSafeInteger(snapshot.points) ||
      snapshot.points < 0
    ) {
      throw new Error("Invalid account points");
    }
    return new LoyaltyAccount(
      snapshot.id,
      snapshot.tier,
      snapshot.active,
      snapshot.suspended,
      snapshot.points
    );
  }

  get points(): number {
    return this._points;
  }

  redeemPoints(pointsToRedeem: number): number {
    if (
      !Number.isSafeInteger(pointsToRedeem) ||
      pointsToRedeem <= 0
    ) {
      throw new Error("Invalid redemption points");
    }
    if (!this._active || this._suspended) {
      throw new Error("Account is not eligible to redeem");
    }
    if (
      this._tier === "STANDARD" &&
      pointsToRedeem > 200
    ) {
      throw new Error("Standard redemption limit exceeded");
    }
    if (this._points < pointsToRedeem) {
      throw new Error("Insufficient points");
    }

    this._points -= pointsToRedeem;
    return this._points;
  }

  snapshot(): LoyaltyAccountSnapshot {
    return {
      id: this.id,
      tier: this._tier,
      active: this._active,
      suspended: this._suspended,
      points: this._points
    };
  }
}
~~~

`LoyaltyAccount` giờ là nơi kiểm soát **bất biến trừ điểm**. Những field nhạy cảm không còn có public setter trong interface TypeScript của entity. `restore()` cho phép adapter tạo object từ dữ liệu đã lưu; `snapshot()` cung cấp dữ liệu để ghi lại mà không đưa tên cột SQL hay JSON API vào entity.

**Giới hạn của ví dụ:** `private`/type-check trong TypeScript không thay thế runtime validation hoặc cơ chế bảo vệ quyền truy cập. Việc khôi phục snapshot từ dữ liệu lưu trữ còn cần kiểm tra tình trạng legacy, enum cũ và số điểm âm từng được cho phép. Siết invariant khi dữ liệu lịch sử không hợp lệ có thể là thay đổi hành vi/migration, cần được đánh giá riêng. Ví dụ tập trung vào Feature Envy, không phải mẫu persistence hoàn chỉnh cho mọi hệ thống.

### 4.2. Application service giữ phần điều phối

~~~typescript
interface AccountsPort {
  load(accountId: string): Promise<LoyaltyAccount | null>;
  save(account: LoyaltyAccount): Promise<void>;
}

class RedemptionApplicationService {
  constructor(private readonly accounts: AccountsPort) {}

  async redeem(
    accountId: string,
    pointsToRedeem: number
  ): Promise<number> {
    const account = await this.accounts.load(accountId);
    if (account === null) {
      throw new Error("Account not found");
    }

    const remainingPoints = account.redeemPoints(pointsToRedeem);
    await this.accounts.save(account);
    return remainingPoints;
  }
}
~~~

Chữ ký public của `redeem(accountId, pointsToRedeem): Promise<number>`, thứ tự `load → kiểm tra → cập nhật → save`, thông điệp lỗi và giá trị trả về được giữ theo ví dụ. Một phần trách nhiệm đã được **chuyển** từ service sang entity, không phải chỉ cắt một hàm dài thành hai file.

### 4.3. Sơ đồ trách nhiệm trước và sau

~~~mermaid
flowchart TB
  subgraph BEFORE["Trước: nghiệp vụ ở ngoài dữ liệu"]
    B1["RedemptionApplicationService"] -->|"đọc active, suspended, tier, points"| B2["LoyaltyAccount: public fields"]
    B1 -->|"ghi trực tiếp points"| B2
    B1 --> B3["AccountsPort: load/save"]
  end
  subgraph AFTER["Sau: mỗi nơi giữ trách nhiệm riêng"]
    A1["RedemptionApplicationService: load/save"] -->|"redeemPoints(amount)"| A2["LoyaltyAccount: invariant & state"]
    A1 --> A3["AccountsPort: persistence"]
  end
~~~

Trong cấu trúc sau, application service vẫn phụ thuộc vào domain entity — đó là một phụ thuộc có ý nghĩa. Nó không còn **biết mọi bước kiểm tra và cách cập nhật các field** của entity.

## 5. Bảo toàn hành vi: test trước khi kết luận việc chuyển method là đúng

Một refactoring tốt phải được kiểm chứng không chỉ bằng việc code “có vẻ OOP hơn”, mà bằng **cùng hợp đồng nghiệp vụ và trạng thái**. Với ví dụ này, test nên bảo vệ:

- Số điểm bị từ chối khi không nguyên dương.
- Tài khoản inactive hoặc suspended không được đổi điểm.
- STANDARD đổi tối đa 200 điểm trong một lần.
- Số dư phải đủ để đổi.
- Khi thất bại, số điểm **không đổi** và repository **không lưu**.
- Khi thành công, số điểm còn lại đúng và trạng thái được lưu đúng một lần.

### 5.1. Unit test trực tiếp bất biến của entity

Ví dụ dùng Vitest, giả định `LoyaltyAccount` đã được import từ module ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

function accountWith(
  overrides: Partial<LoyaltyAccountSnapshot> = {}
): LoyaltyAccount {
  return LoyaltyAccount.restore({
    id: "acct-17",
    tier: "GOLD",
    active: true,
    suspended: false,
    points: 500,
    ...overrides
  });
}

describe("LoyaltyAccount.redeemPoints", () => {
  it("GOLD đổi 120 điểm và còn 380", () => {
    const account = accountWith();

    expect(account.redeemPoints(120)).toBe(380);
    expect(account.points).toBe(380);
  });

  it("STANDARD được đổi tối đa 200 điểm", () => {
    const account = accountWith({
      tier: "STANDARD", points: 500
    });

    expect(account.redeemPoints(200)).toBe(300);
    expect(account.points).toBe(300);
  });

  it("STANDARD đổi 201 điểm bị từ chối, không mất điểm", () => {
    const account = accountWith({
      tier: "STANDARD", points: 500
    });

    expect(() => account.redeemPoints(201)).toThrow(
      "Standard redemption limit exceeded"
    );
    expect(account.points).toBe(500);
  });

  it("tài khoản suspended không được đổi điểm", () => {
    const account = accountWith({ suspended: true });

    expect(() => account.redeemPoints(20)).toThrow(
      "Account is not eligible to redeem"
    );
    expect(account.points).toBe(500);
  });

  it("không cho âm điểm hoặc đổi số không hợp lệ", () => {
    const account = accountWith({ points: 50 });

    expect(() => account.redeemPoints(51)).toThrow(
      "Insufficient points"
    );
    expect(() => account.redeemPoints(0)).toThrow(
      "Invalid redemption points"
    );
    expect(() => account.redeemPoints(1.5)).toThrow(
      "Invalid redemption points"
    );
    expect(account.points).toBe(50);
  });
});
~~~

Test trên dùng **expected value từ đặc tả minh họa**, không gọi cùng hàm hai lần để tự tạo đáp án. Thứ tự các kiểm tra trong method ảnh hưởng **thông điệp lỗi** khi nhiều điều kiện đồng thời không hợp lệ; nếu hợp đồng thực tế quy định ưu tiên lỗi khác, cần giữ thứ tự đó khi Move Method.

### 5.2. Test application service: lưu đúng khi thành công

~~~typescript
import { expect, it, vi } from "vitest";

it("service chỉ điều phối load, redeemPoints và save", async () => {
  const account = accountWith({ points: 500 });
  const load = vi.fn(async (_id: string) => account);
  const save = vi.fn(async (_account: LoyaltyAccount) => {});
  const service = new RedemptionApplicationService({ load, save });

  const remaining = await service.redeem("acct-17", 120);

  expect(remaining).toBe(380);
  expect(load).toHaveBeenCalledWith("acct-17");
  expect(save).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledWith(account);
  expect(account.snapshot().points).toBe(380);
});

it("service không lưu khi tài khoản từ chối đổi điểm", async () => {
  const account = accountWith({
    tier: "STANDARD", points: 500
  });
  const load = vi.fn(async (_id: string) => account);
  const save = vi.fn(async (_account: LoyaltyAccount) => {});
  const service = new RedemptionApplicationService({ load, save });

  await expect(service.redeem("acct-17", 201))
    .rejects.toThrow("Standard redemption limit exceeded");
  expect(save).not.toHaveBeenCalled();
  expect(account.points).toBe(500);
});
~~~

Ở đây `AccountsPort` là **hợp đồng hạ tầng**: test dùng fake repository, không cần DB để xác nhận điều phối cơ bản. Trong hệ thống thật, cần thêm integration test cho mapping và transaction: domain method cập nhật object không có nghĩa ORM chắc chắn phát hiện thay đổi hoặc save đảm bảo atomic.

### 5.3. Một giới hạn quan trọng: Move Method không tự chống double-spend

Giả sử hai request cùng đọc `points = 500`, mỗi request đổi 400 điểm trên **hai bản object khác nhau**, rồi cùng ghi `points = 100` vào database. Cả hai có thể được trả thành công dù thực tế tổng đã đổi 800 điểm. Đưa `redeemPoints()` vào entity **không giải quyết concurrency xuyên transaction**.

Cần xác minh các cơ chế như **optimistic locking bằng version, update có điều kiện `points >= amount`, transaction/locking thích hợp hoặc ledger sự kiện** theo yêu cầu hệ thống. Với điểm có giá trị tài chính, đây là điều kiện an toàn riêng, không thể xem một unit test domain là đủ.

## 6. Nhận diện qua “data envy” và “behavior envy”

Feature Envy có thể biểu hiện dưới hai hình thức có liên quan nhưng không giống hệt nhau.

### 6.1. Data envy: truy cập dữ liệu của đối tượng khác quá sâu

~~~typescript
function shippingLabel(order: Order): string {
  const name = order.customer.profile.fullName;
  const street = order.customer.address.street;
  const city = order.customer.address.city;
  const postalCode = order.customer.address.postalCode;
  return name + "\n" + street + ", " + city + " " + postalCode;
}
~~~

Đoạn này đi qua nhiều cấu trúc của `order.customer`. Nó tạo **coupling vào cấu trúc dữ liệu sâu**; nếu `Address` thay cách lưu tên thành phố hoặc postal code, code in nhãn bị ảnh hưởng. Nhưng vì kết quả là **nhãn cho đơn vị vận chuyển**, không nhất thiết nên chuyển toàn bộ `shippingLabel()` vào `Customer`.

Có thể chọn một cách tách ranh giới khác:

- `Address` cung cấp một **đại diện địa chỉ phù hợp với nghiệp vụ** hoặc snapshot có tên rõ.
- Một **ShippingLabelFormatter** nhận `RecipientAddress` đã được chuẩn hóa và tạo chuỗi theo hợp đồng hãng vận chuyển.
- `Order` hoặc application service chọn **địa chỉ giao của đơn**, không bắt formatter điều hướng qua toàn bộ graph `order.customer`.

Đừng chuyển formatter vào `Customer` nếu việc đó làm entity phụ thuộc tiêu chuẩn label, locale hoặc API bên thứ ba. Mùi ở đây có thể là **Inappropriate Intimacy**, **Message Chain** hoặc một ranh giới DTO chưa rõ, chứ không nhất thiết phải Move Method theo nghĩa đơn giản.

### 6.2. Behavior envy: quyết định và cập nhật thuộc tính của đối tượng khác

~~~typescript
function closeTicket(ticket: SupportTicket): void {
  if (ticket.status !== "OPEN") {
    throw new Error("Cannot close this ticket");
  }
  ticket.status = "CLOSED";
  ticket.closedAt = new Date();
}
~~~

Nếu việc đóng ticket là **một chuyển trạng thái của chính SupportTicket**, phương thức ngoài có thể đang chiếm trách nhiệm của entity. Có thể chuyển thành `ticket.close(at)`, với thời gian được cung cấp tường minh để test dễ dàng; service giữ trách nhiệm kiểm tra quyền, transaction và persistence.

**Không nên đưa `new Date()` hoặc truy cập database vào entity chỉ để giảm số field được đọc.** Nếu entity cần thời điểm, cho ứng dụng/clock adapter cung cấp timestamp đáng tin cậy theo hợp đồng.

## 7. Phản ví dụ quan trọng: nhiều dữ liệu của khách hàng nhưng hành vi thuộc policy

Giả sử `MarketingPromotionPolicy` tính giảm giá bằng cách xét `customer.tier`, `customer.points`, `customer.createdAt`, kênh bán và ngân sách chương trình. Nó đọc nhiều field của khách hàng nhưng **chính chương trình marketing** mới sở hữu lý do thay đổi.

~~~typescript
type CustomerFacts = Readonly<{
  tier: "STANDARD" | "GOLD";
  points: number;
  createdAt: Date;
}>;

type PromotionRules = Readonly<{
  minPoints: number;
  startAt: Date;
  endAt: Date;
  eligibleTier: "GOLD";
}>;

function isEligibleForPromotion(
  customer: CustomerFacts,
  rules: PromotionRules,
  at: Date
): boolean {
  return (
    customer.tier === rules.eligibleTier &&
    customer.points >= rules.minPoints &&
    customer.createdAt.getTime() <= at.getTime() &&
    rules.startAt.getTime() <= at.getTime() &&
    at.getTime() < rules.endAt.getTime()
  );
}
~~~

Đây là ví dụ **policy thuần** có input tường minh. Các quy tắc về thời điểm và minPoints là của chương trình; `Customer` chỉ cung cấp dữ kiện đã được xác thực. Nếu chuyển nó thành `customer.isEligibleForEveryPromotion(rules, at)`, customer sẽ phải biết lịch chiến dịch, ngân sách, các ưu đãi thay đổi liên tục và có thể trở thành Large Class.

**Điều cần kiểm tra:** `CustomerFacts` nên được snapshot vào lời gọi theo quy tắc tin cậy; không để policy tự đọc một singleton `currentCustomer` hoặc `currentPromotion` thay đổi giữa các request. Hàm ví dụ không xử lý timezone business date và mọi điều kiện chiến dịch thực, nên không nên dùng nguyên nó cho chính sách thật mà thiếu đặc tả.

### 7.1. Bằng chứng để quyết định entity hay policy

| Câu hỏi | Nghiêng về entity/value object | Nghiêng về domain policy/service |
| --- | --- | --- |
| Ai là người sở hữu quy tắc? | Chủ sở hữu của account/order/address | Chủ sở hữu chương trình, giá, thuế hoặc hạn mức ngoài entity |
| Quy tắc phải đúng ở mọi thao tác của entity? | Có, là invariant của chính entity | Chỉ đúng khi thực hiện use case hoặc chiến dịch cụ thể |
| Cần dữ liệu từ bao nhiêu đối tượng? | Chủ yếu state của một entity/value object | Nhiều entity, version, bảng giá hoặc dependency ngoài |
| Điều gì thay khi policy đổi? | Khái niệm/hành vi nội tại của entity | Chính sách độc lập trong module tương ứng |
| Thêm method có khiến entity biết hạ tầng? | Không; method thuần và có tham số rõ | Có nguy cơ kéo DB, HTTP, template hoặc vendor vào entity |
| Ai phải test quyết định? | Bộ test invariant/domain của entity | Bộ test contract policy và use case phối hợp |

Đây là **các tín hiệu định hướng**, không phải luật cứng. Một domain service đôi khi là nơi đúng nhất để thực hiện quy tắc **giữa nhiều aggregate**; một value object nhỏ có thể sở hữu cách tính thuộc tính của nó. Cần dựa vào mô hình miền, không áp chuẩn “mọi logic phải nằm trong class chứa field”.

## 8. Phản ví dụ khác: mapper và serializer được phép đọc nhiều field

Một API V1 yêu cầu payload:

~~~json
{
  "account_id": "acct-17",
  "tier": "GOLD",
  "points": 380
}
~~~

Adapter có thể cần đọc `id`, `tier`, `points` từ snapshot:

~~~typescript
type LoyaltyResponseV1 = Readonly<{
  account_id: string;
  tier: MembershipTier;
  points: number;
}>;

function toLoyaltyResponseV1(
  account: LoyaltyAccount
): LoyaltyResponseV1 {
  const snapshot = account.snapshot();
  return {
    account_id: snapshot.id,
    tier: snapshot.tier,
    points: snapshot.points
  };
}
~~~

Đây **không tự động là Feature Envy**. Mục tiêu của hàm là **chuyển một dạng dữ liệu nội bộ sang hợp đồng API**, không phải quyết định cách tài khoản được đổi điểm. Đưa `toLoyaltyResponseV1` vào entity có thể khiến domain phụ thuộc tên trường HTTP `account_id` và lịch versioning của API.

Tương tự:

- Một ORM mapper đọc nhiều field để ghi row SQL là hợp lý nếu nó thuộc **tầng persistence**.
- Một read-model query kết hợp Customer và Invoice cho báo cáo không nhất thiết thuộc về một trong hai entity.
- Một formatter cần đọc nhiều thông tin để tạo văn bản theo contract có thể nằm ở **presentation/adapter**.
- Một application service gọi nhiều collaborator để thực hiện use case có thể là **orchestrator**, không phải Feature Envy.

**Dữ liệu đi qua ranh giới** khác với **quy tắc nghiệp vụ bị đặt sai ranh giới**. Hãy tách hai hiện tượng.

## 9. Move Method: quy trình chọn đúng chỗ thay vì chuyển theo số lần getter

Kỹ thuật **Move Method** hữu ích khi phương thức sử dụng dữ liệu và hành vi của một đối tượng khác nhiều hơn trách nhiệm của đối tượng chứa nó, và nơi mới có quyền sở hữu tự nhiên.

### Bước 1 — Mô tả trách nhiệm bằng ngôn ngữ miền

Không đặt vấn đề “method này có bảy lần `account.`”. Hãy viết: “Method thực hiện **đổi điểm của một loyalty account**, bảo vệ trạng thái và cập nhật số dư của account.” Mô tả đó mới giúp chọn owner.

### Bước 2 — Liệt kê input, output, side effect và lỗi

Trước khi di chuyển, ghi:

- Input: account ID, số điểm đổi, caller đã được xác thực.
- Output: số điểm còn lại.
- Domain mutation: giảm điểm khi thành công.
- IO: `load`, `save` qua repository.
- Error: không tìm thấy, số điểm không hợp lệ, account không đủ điều kiện, vượt hạn mức, không đủ điểm.
- Concurrency: các request khác có thể cập nhật cùng tài khoản.

Phân biệt **logic có thể thuộc entity** với **IO và authorization thuộc use case/boundary**.

### Bước 3 — Chuyển một quyết định có ownership rõ

Tạo `LoyaltyAccount.redeemPoints()`, giữ validation và update điểm **trong cùng một thao tác**. Sau đó application service chỉ tải, gọi method và lưu.

### Bước 4 — Bảo vệ khả năng khôi phục và lưu trữ

Nếu ORM trước đây gán `account.points` trực tiếp, việc chuyển field thành private sẽ ảnh hưởng hydration/dirty tracking. Có thể dùng `snapshot()` và `restore()` qua mapper hoặc cấu hình ORM đúng cách. **Đừng mở public setters vô kiểm soát để “chữa” lỗi ORM** mà làm mất invariant vừa thêm.

### Bước 5 — Chuyển mọi call site và test

Tìm mọi đường đổi điểm: web API, batch, admin, event consumer, scheduled job. Nếu một đường vẫn gán `account.points -= n`, invariant có thể tiếp tục bị bỏ qua. Test mỗi đường theo hợp đồng, không chỉ test entity.

### Bước 6 — Xem lại kết quả

Phương thức được chuyển có giúp **người sửa quy tắc biết nơi phải thay** không? Hay class mới trở thành điểm chứa đủ thứ như template email, thuế, shipping và billing? Nếu xuất hiện coupling mới, phải tách policy hoặc orchestrator thay vì đẩy mọi logic vào một entity.

## 10. Khi nên dùng kỹ thuật khác Move Method

| Tình huống | Kỹ thuật cân nhắc | Vì sao? |
| --- | --- | --- |
| Hàm lặp lại một kiểm tra invariant của cùng entity | **Move Method**, **Encapsulate Field** | Đưa điều kiện và thay đổi state về nơi sở hữu |
| Hàm ngoài vừa IO vừa chứa một phần logic thuần của entity | **Extract Function** phần thuần rồi **Move Method** | Giữ application service điều phối IO |
| Dữ liệu liên quan tạo khái niệm miền riêng | **Extract Class/Value Object** | Tập trung invariant vào một loại dữ liệu đúng nghĩa |
| Quy tắc thuộc chiến dịch/thuế/giá độc lập | **Domain Policy/Service** hoặc hàm thuần nhận facts | Không kéo policy thay đổi độc lập vào entity |
| Chuỗi `a.b.c.d` chỉ để định dạng | **Hide Delegate**, snapshot/DTO hoặc mapper | Giảm coupling cấu trúc nhưng giữ format ở adapter |
| Hàm chỉ copy field sang JSON/row SQL | Giữ **mapper/serializer** rõ hợp đồng | Truy cập nhiều dữ liệu là bản chất của biên |
| Một lớp chứa nhiều rule không liên quan | **Extract Class**, chia trách nhiệm | Tránh tạo Large Class khi Move Method |
| Nhiều nơi sao chép một chính sách | Tập trung **một nguồn quy tắc**, chọn owner sau xác minh | Giảm Duplicate Code/Shotgun Surgery |
| Interface có một implementation dùng như port thật | Có thể **giữ nguyên** | Dependency boundary có giá trị dù nhỏ |

Đừng chọn một pattern trước rồi tìm dấu hiệu để biện minh. **Refactoring là hệ quả của chẩn đoán trách nhiệm**, không phải mục tiêu hình thức.

## 11. Phân biệt Feature Envy với các smell gần nó

| Smell | Dấu hiệu có thể cùng xuất hiện | Câu hỏi phân biệt |
| --- | --- | --- |
| **Data Class** | Entity chỉ có field/getter, logic của nó ở service khác | Đối tượng có invariant cần bảo vệ hay là DTO/read model thuần? |
| **Inappropriate Intimacy** | Hai class biết chi tiết nội bộ của nhau quá nhiều | Có sự phụ thuộc hai chiều hoặc thông tin riêng bị lộ không? |
| **Message Chains** | Nhiều truy cập kiểu `order.customer.address.city` | Có rò rỉ cấu trúc graph dù chưa có rule bị đặt sai không? |
| **Long Method** | Method vừa xử lý IO vừa kiểm tra rất nhiều field của object khác | Có thể trích và chuyển phần trách nhiệm thực sự của entity không? |
| **Large Class** | Một service chứa nhiều rule của các entity khác nhau | Có nhiều lý do thay đổi trong cùng class không? |
| **Duplicate Code** | Nhiều caller sao chép cùng kiểm tra trạng thái của entity | Các đoạn có cùng một quy tắc hay chỉ giống cú pháp? |
| **Shotgun Surgery** | Mỗi lần đổi invariant phải sửa API, batch, job và service | Có bằng chứng lịch sử về các điểm sửa đồng bộ không? |
| **Primitive Obsession** | Service thao tác `points: number`, `tier: string` không có validation | Có nên dùng value object/union và invariant rõ? |
| **Middle Man** | Sau Move Method, service chỉ còn gọi một method của entity | Service còn điều phối load, auth, transaction, save không? |

Một hàm có thể vừa **Feature Envy** vừa **Long Method**, nhưng chỉ rút từ 100 dòng xuống 20 dòng không chứng minh nó đã về đúng nơi. Ngược lại, một service 10 dòng vẫn có thể vi phạm invariant quan trọng nếu nó tự sửa state của entity. Mỗi smell cần **bằng chứng riêng**, không quy kết lẫn nhau chỉ vì chúng thường xuất hiện cùng.

### 11.1. Đừng dùng “dấu chấm” làm thước đo duy nhất

~~~typescript
// Một mapper ở biên; truy cập nhiều field là đúng nhiệm vụ.
const response = {
  id: invoice.id,
  issuedAt: invoice.issuedAt,
  totalVnd: invoice.totalVnd
};

// Một quyết định miền bị phân tán; ít dấu chấm vẫn có thể sai chỗ.
if (invoice.status === "DRAFT") {
  invoice.status = "ISSUED";
}
~~~

Đoạn thứ hai chỉ chạm một field `status` nhưng có thể phá invariant nếu hóa đơn còn cần `issuedAt` và kiểm tra các điều kiện phát hành. **Chất lượng quyết định** quan trọng hơn số lần đọc dữ liệu.

## 12. Dùng chỉ số và lịch sử thay đổi để ưu tiên điều tra

Công cụ phân tích tĩnh có thể đo số field thuộc `this` và số field của collaborator được truy cập, hoặc phát hiện chuỗi getter dài. Đây là **tín hiệu ưu tiên review**, không phải chứng cứ cuối cùng.

| Nguồn bằng chứng | Có thể quan sát gì? | Giới hạn |
| --- | --- | --- |
| Số lần truy cập field/getter của class khác | Method lệ thuộc mạnh vào dữ liệu bên ngoài | Mapper và orchestrator có thể truy cập nhiều dữ liệu hợp lý |
| Độ sâu chuỗi truy cập | Coupling vào cấu trúc object graph | DTO đọc một lần hoặc formatter có thể cần dữ liệu sâu |
| Số điểm ghi state từ bên ngoài | Entity có thể bị sửa không qua invariant | ORM/mapper có thể có đường hydration riêng được kiểm soát |
| Co-change trong lịch sử PR | Rule và field liên quan thường thay cùng nhau ở nhiều file | Commit formatter/migration không chứng minh cùng quy tắc |
| Lỗi do bỏ sót validation | Chi phí thực tế của việc để rule ở nhiều nơi | Không có incident không có nghĩa an toàn |
| Nơi chứa unit test | Test invariant nằm ở service với nhiều mock IO | Có thể là dấu hiệu rule nên được test thuần hơn |
| Dependency direction | Entity có đang bị phụ thuộc UI, DB hoặc vendor? | Move Method sai có thể gây coupling ngược |
| Số consumer công khai | Chi phí thay public getter/method khi di chuyển | Search cục bộ có thể không thấy plugin/SDK bên ngoài |

Không có công thức “foreign accesses > self accesses ⇒ Move Method”. Một phương thức có thể **chủ ý dùng nhiều dữ liệu của nhiều entity**, ví dụ tính phí liên đơn hàng, khách hàng, bảng thuế; lựa chọn đúng có thể là domain service/policy. Chỉ số giúp tìm vùng nóng cần đọc, còn quyết định dựa vào **khái niệm và vòng đời của quy tắc**.

### 12.1. Bằng chứng nào mạnh hơn?

Một nhận định kiểu “Method có 12 lời gọi `account.getX()`” chỉ phản ánh cấu trúc. Bằng chứng mạnh hơn là:

1. Đặc tả nói **việc đổi điểm thuộc LoyaltyAccount** và phải giữ các bất biến cùng nhau.
2. Cả web API và batch job đang **sao chép điều kiện đổi điểm**.
3. Một lần thay hạn mức đã sửa web API nhưng quên job, gây sai dữ liệu.
4. Test khó bảo vệ việc không có đường nào gán điểm trực tiếp.

Khi có bằng chứng như vậy, việc chuyển rule vào `LoyaltyAccount.redeemPoints()` có **lý do bảo trì và tính đúng**, không phải chỉ phù hợp một chỉ số style.

## 13. Bẫy refactoring Feature Envy

### Bẫy A — Chuyển mọi hàm đọc entity vào entity

Serializer, formatter, report projection, controller mapping và policy liên miền thường **cần đọc dữ liệu**. Nếu chuyển toàn bộ vào entity, class có thể phụ thuộc transport, template và mọi đội nghiệp vụ. Giữ các ranh giới có hợp đồng riêng.

### Bẫy B — Đẩy IO vào entity

`account.redeemPoints()` không cần tự kết nối database và gửi email. Application service vẫn chịu trách nhiệm load/save, transaction, quyền và side effect. Dồn IO vào entity có thể làm unit test phức tạp và phụ thuộc hạ tầng.

### Bẫy C — Dời một phần điều kiện nhưng để public setter

Nếu đã thêm `account.redeemPoints()` nhưng caller vẫn có thể `account.points = -5`, invariant chưa được bảo vệ triệt để. Cần **Encapsulate Field** và xem mọi đường tạo/khôi phục object.

### Bẫy D — Biến một chính sách chiến dịch thành invariant vĩnh viễn

Ngưỡng 200 điểm ở ví dụ chỉ nên ở `LoyaltyAccount` nếu thực sự là quy tắc của tài khoản. Nếu hạn mức thay theo campaign, tenant hay thời điểm, nên thuộc policy có version/đặc tả riêng. Thêm field `marketingCampaign` vào account có thể là dấu hiệu abstraction sai.

### Bẫy E — Đổi hành vi trong lúc Move Method

Thay `>` bằng `>=`, đổi thứ tự validation hoặc tính lại điểm theo công thức khác có thể làm thay exception/giá trị trả về. Trong một refactor bảo toàn hành vi, hãy **giữ thứ tự và biểu thức cũ** trước, sửa nghiệp vụ bằng thay đổi riêng có test.

### Bẫy F — Đổi public API và database cùng lúc

Trước đây ORM có thể gán `account.points` trực tiếp hoặc JSON serializer lấy public field. Sau khi encapsulate, cần **persistence mapper** và **response serializer** để giữ schema hiện hữu. Không trả thẳng domain object mới rồi giả định client đọc đúng format.

### Bẫy G — Tưởng đã giải quyết concurrency

Domain method giúp một object không bị trừ điểm sai trong **một thao tác**, nhưng không bảo vệ hai transaction load cùng snapshot và ghi đè. Cần transaction/optimistic lock/conditional update có test riêng.

### Bẫy H — Di chuyển đến nơi không có quyền sở hữu

Nếu chính sách phụ thuộc cả bảng giá, địa chỉ, hợp đồng vận chuyển và thời điểm hiệu lực, chuyển nó vào `Address` chỉ vì method đọc nhiều field địa chỉ có thể làm entity biết quá nhiều về các miền khác.

### Bẫy I — Tạo class/strategy quá nhiều cho một điều kiện đơn giản

Một kiểm tra `account.points >= cost` có thể nằm trong `redeemPoints()` hoặc một hàm rõ tên. Không cần factory, plugin registry và hierarchy nếu chưa có biến thể hoặc hợp đồng mở rộng thật.

### Bẫy J — Bỏ qua quyền truy cập và xác thực

Đưa `redeemPoints()` vào entity không thay thế việc kiểm tra **ai được phép đổi điểm của tài khoản nào**, anti-fraud, giới hạn request và cơ chế idempotency. Đó là những trách nhiệm cần xác minh ở boundary/use case phù hợp.

## 14. Các câu hỏi review giúp tìm đúng chủ sở hữu

Thay vì nhận xét chung “hàm này envy đối tượng khác”, hãy hỏi:

1. **Hàm quyết định điều gì?** Định dạng dữ liệu, điều phối tác vụ, hay bảo vệ trạng thái nghiệp vụ?
2. **Nó đọc và sửa dữ liệu của ai?** Một entity, nhiều aggregate, hay contract transport?
3. **Ai chịu trách nhiệm khi quy tắc thay đổi?** Chủ sở hữu entity hay một policy độc lập?
4. **Đổi field của X có làm nhiều class khác sửa theo không?** Có bằng chứng lịch sử nào?
5. **Nếu chuyển method vào X, X có cần import DB, HTTP, vendor SDK hay marketing policy không?**
6. **Caller có thể bỏ qua method mới bằng public setters không?**
7. **Việc chuyển có làm lớp nhận lớn lên và khó bảo trì không?**
8. **Test nào chứng minh cùng output, exception, state mutation và IO order?**
9. **Dữ liệu lịch sử và serializer có chấp nhận model mới không?**
10. **Nên Move Method, tách policy, đưa ra value object hay giữ nguyên mapper?**

### 14.1. Mẫu ghi nhận chẩn đoán

~~~text
Ứng viên:
- RedemptionApplicationService.redeem(accountId, points)
- LoyaltyAccount (dữ liệu điểm, tier và trạng thái)

Quan sát:
- Service đọc account.active, suspended, tier, points.
- Service trực tiếp trừ account.points rồi save.
- Account không bảo vệ bất biến số điểm.

Giả thuyết:
- Quy tắc đổi điểm thuộc LoyaltyAccount,
  trong khi service chỉ nên điều phối load/save.

Cần xác minh:
- Hạn mức STANDARD 200 có phải invariant của account không?
- Batch/import/admin có đường đổi điểm riêng nào không?
- API/ORM có phụ thuộc public setters không?
- Hệ thống có transaction chống double-spend không?

Phương án:
- Move logic đổi điểm vào LoyaltyAccount.redeemPoints().
- Encapsulate points/status; giữ repository ở application service.
- Dùng snapshot/mapper để tương thích dữ liệu lưu trữ.

Kiểm chứng:
- Test GOLD và STANDARD, biên 200/201, điểm không đủ.
- Test thất bại không sửa điểm/không gọi save.
- Integration test ORM/DB, locking và contract API nếu có.
~~~

Mẫu này giúp reviewer phân biệt **suy đoán ban đầu** với **kết luận sau xác minh**. Nếu ngưỡng đổi điểm thuộc chiến dịch độc lập, quyết định có thể chuyển thành “giữ rule ở LoyaltyPolicy, không Move toàn bộ vào account”.

## 15. Bài luyện phân loại hành vi đặt sai chỗ

Với mỗi tình huống, hãy trả lời: **(1)** có dấu hiệu Feature Envy không, **(2)** dữ liệu và bất biến do ai sở hữu, **(3)** kỹ thuật phù hợp, **(4)** phải test điều gì?

### Tình huống A — Phát hành hóa đơn

`BillingService` kiểm tra `invoice.status === "DRAFT"`, sau đó gán `invoice.status = "ISSUED"` và `invoice.issuedAt = now`. Một job khác chỉ gán status mà quên timestamp.

**Gợi ý:** Có bằng chứng về invariant của `Invoice` nằm ngoài entity. Ứng viên **Feature Envy + Data Class/Duplicate Code**. Cân nhắc `invoice.issue(now)` đóng gói chuyển trạng thái; application service giữ quyền, repository và transaction. Test DRAFT/ISSUED, ngày phát hành và mọi đường ghi.

### Tình huống B — Serializer trả API V1

`AccountResponseMapper` đọc mười getter của `LoyaltyAccount` để tạo JSON theo schema V1, không quyết định điểm có được đổi hay không.

**Gợi ý:** Chưa đủ bằng chứng Feature Envy. Đây có thể là **mapper hợp lệ ở biên API**. Giữ mapping theo hợp đồng, test tên field, kiểu, null/optional và compatibility. Đừng đưa snake_case HTTP vào entity chỉ để giảm getter.

### Tình huống C — Chính sách khuyến mãi

`PromotionPolicy` kiểm tra tier, điểm, ngày tham gia, campaign budget và thời gian hiệu lực để xác định mã giảm giá. Điều kiện này đổi theo từng chiến dịch.

**Gợi ý:** Đọc nhiều dữ liệu Customer nhưng **policy có nguồn sở hữu độc lập**. Giữ policy hoặc tách thành các hàm thuần có input tường minh; không tự đẩy sang Customer. Test version, thời điểm và điều kiện chiến dịch.

### Tình huống D — Đổi điểm trực tiếp từ nhiều controller

Web API và admin batch đều tính `points = points - amount` và tự kiểm tra `active` trước khi lưu; một đường quên kiểm tra `suspended`.

**Gợi ý:** Feature Envy và **trùng invariant** có bằng chứng. Đưa thao tác đổi điểm về một owner, thay setter công khai, test các caller và concurrency ở persistence. Xác minh admin có ngoại lệ nghiệp vụ được đặc tả riêng hay không.

### Tình huống E — Tạo nhãn vận chuyển

`ShippingLabelFormatter` đọc `order.shippingAddress` rồi render tên, đường và mã bưu chính theo chuẩn của hãng vận chuyển. Không sửa Order/Address.

**Gợi ý:** Có truy cập cấu trúc dữ liệu bên ngoài nhưng **format giao thức vận chuyển** có thể đúng là trách nhiệm formatter/adapter. Có thể cần `RecipientAddress` snapshot để giảm coupling; không mặc định Move Method sang Address.

### Tình huống F — Tính subtotal từ nhiều dòng hàng

`OrderService` duyệt `order.lines` để cộng `unitPriceVnd × quantity`, và ba service khác cũng tự tính subtotal trên cùng snapshot đơn giá.

**Gợi ý:** Nếu subtotal là quy tắc nội tại của Order, cân nhắc `order.subtotalVnd()` hoặc hàm thuần thuộc module Order. Nếu giá được lấy từ hệ thống pricing theo kỳ hiệu lực, phải phân biệt **chọn đơn giá** với **cộng những giá đã khóa**. Test công thức, đơn vị, rounding và snapshot.

### Tình huống G — Application service điều phối nhiều collaborator

`CheckoutService` gọi `inventory.reserve()`, `orders.save()`, `receipts.send()` theo thứ tự, không truy cập sâu nội bộ collaborator.

**Gợi ý:** Đây có thể là **orchestration hợp lệ**, không phải Feature Envy chỉ vì service gọi nhiều đối tượng. Cần test thứ tự side effect, lỗi và transaction/compensation. Không dời toàn bộ luồng vào Order entity.

### Tình huống H — Một helper đọc nhiều field của Value Object

`GeoUtils` tính khoảng cách bằng `pointA.lat`, `pointA.long`, `pointB.lat`, `pointB.long`; hiện có nhiều nơi sao chép cùng công thức.

**Gợi ý:** Có thể chuyển phép tính sang `GeoPoint.distanceTo(other)` hoặc module hình học chung nếu đây là trách nhiệm ổn định của value object. Cần test đơn vị, hệ tọa độ, khoảng cách biên và độ chính xác; không tạo method ở đối tượng không sở hữu hệ tọa độ.

### Tình huống I — Quy tắc liên hai aggregate

Để chuyển tín dụng giữa tài khoản A và B, service phải kiểm tra hạn mức từ hai tài khoản và policy giao dịch, rồi commit atomically. Có nhiều field của cả A và B được đọc.

**Gợi ý:** Không thể chuyển cả quy trình vào **một** account chỉ vì đếm được nhiều getter. Có thể giữ **domain/application service điều phối liên aggregate**, cho từng account sở hữu các bất biến riêng và repository/transaction giữ atomicity. Test race, rollback và authorization.

### Tình huống J — Thay đổi field dẫn tới hàng loạt PR

Mỗi lần đổi khái niệm `membershipStatus`, các service tính điểm, đổi điểm và nâng hạng đều phải sửa điều kiện riêng; có lỗi do bỏ sót.

**Gợi ý:** Bằng chứng về **thay đổi phân tán** củng cố nghi vấn Feature Envy, Duplicate Code và Shotgun Surgery. Tìm nguồn chính sách/owner, đưa các quyết định cùng invariant về một nơi; tránh gom các rule có lý do thay đổi độc lập.

## 16. Quy trình refactoring an toàn trong dự án thực

Một lộ trình từ phát hiện đến kiểm chứng:

1. **Khoanh vùng hàm nghi vấn.** Ghi class chứa hàm, collaborator nào bị đọc/ghi, dữ liệu nào được sử dụng và mục đích nghiệp vụ của hàm.
2. **Lập bản đồ người sở hữu.** Phân biệt domain entity, value object, policy, application service, DTO và adapter; không dựa vào tên `Manager` hay số getter.
3. **Xem đặc tả và lịch sử thay đổi.** Điều kiện có phải invariant chung không, có bị sao chép ở các luồng khác không, có ai sở hữu rule độc lập không?
4. **Xác định hợp đồng.** Input/output, exception, state mutation, order of IO, authorization, persistence schema, public API và tình huống lỗi.
5. **Viết test trước thay đổi.** Trường hợp hợp lệ, không hợp lệ, giá trị biên, trạng thái trước/sau và contract của các caller.
6. **Tách phần hành vi có owner rõ.** Dùng Extract Function nếu cần, rồi Move Method/Encapsulate Field; không đưa IO trái tầng vào entity.
7. **Chuyển caller và adapter.** Giữ HTTP/DB schema bằng mapper, thay đường ghi trực tiếp đã xác minh, duy trì compatibility nếu cần.
8. **Chạy test/typecheck/integration phù hợp.** Xác minh ORM dirty tracking, transaction, optimistic lock và side effect theo phạm vi thay đổi.
9. **Đọc lại dependency direction.** Entity mới có phải import SDK, database hay formatter không? Có tạo Large Class, cyclic dependency hoặc module chung quá lớn không?
10. **Đánh giá lợi ích bảo trì.** Khi yêu cầu mới về invariant đến, người sửa biết chính xác nơi sửa chưa? Các đường bypass đã bị loại hoặc kiểm soát chưa?

Nếu phát hiện hai quy tắc đang khác nhau và một bên có bug, cần xác định **đặc tả đúng** trước khi gom. Một Move Method thực hiện “bản nào thấy hợp lý hơn” có thể phá hành vi có chủ đích của luồng khác. Có thể tách refactoring khỏi sửa bug nếu phạm vi đủ rõ.

## 17. Checklist nhận diện Feature Envy

- [ ] Tôi mô tả được **hành vi và quy tắc nghiệp vụ** của hàm thay vì chỉ đếm getter chưa?
- [ ] Hàm đọc nhiều field của object khác **để ra quyết định về chính object đó**, hay để mapping/hiển thị/điều phối?
- [ ] Có thao tác **ghi state của đối tượng khác** làm bypass invariant không?
- [ ] Đối tượng bị truy cập có **quyền sở hữu tự nhiên** của quyết định này không?
- [ ] Nếu chuyển method, entity có bị phụ thuộc DB, HTTP, vendor hay policy độc lập không?
- [ ] Một chính sách đang nằm ngoài entity có thực sự là **invariant**, hay chỉ là campaign/price/tax policy có vòng đời riêng?
- [ ] Có nhiều nơi sao chép cùng quyết định gây **Duplicate Code** hoặc **Shotgun Surgery** không?
- [ ] Có bằng chứng PR/incident cho thấy field đổi làm nhiều service phải sửa đồng bộ không?
- [ ] Sau Move Method, đã **Encapsulate Field** và kiểm soát các đường thay state chưa?
- [ ] Application service có giữ trách nhiệm **authorization, load/save và transaction** không?
- [ ] Test có bảo vệ **giá trị biên, exception, trạng thái khi lỗi và khi thành công** không?
- [ ] ORM/serializer/API V1 có phụ thuộc field/getter đã thay đổi không?
- [ ] Có đánh giá **concurrency, lost update và idempotency** ở persistence thay vì cho rằng entity tự giải quyết không?
- [ ] Khi di chuyển, có tạo Large Class, cyclic dependency hoặc che một policy liên miền vào entity không?
- [ ] Cách tổ chức mới có giảm **chi phí hiểu và sửa đổi**, không chỉ giảm số dấu chấm trong code không?

**Điều cần nhớ:** Feature Envy là **dấu hiệu hành vi có thể đang nằm xa nơi sở hữu dữ liệu và bất biến của nó**. Đọc nhiều field của lớp khác chỉ là điểm khởi đầu; quyết định cần dựa vào **ý nghĩa nghiệp vụ, lý do thay đổi, quyền sở hữu và hợp đồng**. Khi một service tự kiểm tra và sửa state của entity, Move Method và Encapsulate Field có thể giúp tập trung quy tắc và giảm rủi ro bỏ sót. Nhưng khi hành vi thuộc **policy liên miền, orchestration hoặc adapter**, việc đọc dữ liệu có thể chính đáng. Hãy kiểm chứng bằng test và ngữ cảnh, rồi chuyển **đúng phần trách nhiệm** — không chuyển mọi logic chỉ vì muốn code trông “ít phụ thuộc” hơn.
