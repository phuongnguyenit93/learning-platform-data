# Thiết kế quan hệ cộng tác giữa lớp cũ và lớp mới

Tách một phần trách nhiệm khỏi **Large Class** mới là nửa công việc. Nửa còn lại là thiết kế cách **lớp cũ và lớp mới cùng thực hiện một use case**: ai sở hữu dữ liệu, ai ra quyết định, ai gọi ai, đối tượng mới sống bao lâu và các điểm gọi hiện có sẽ thay đổi thế nào. Nếu xử lý thiếu cẩn thận, một “lớp quá lớn” có thể trở thành hai lớp gọi qua gọi lại, sao chép trạng thái hoặc tạo thêm nhiều nơi phải sửa.

Bài học thuộc chương **Lớp quá lớn** của học phần Code Smell. Ta sẽ nhận diện dấu hiệu trách nhiệm bị trộn, kiểm chứng bằng ngữ cảnh và test, sau đó thiết kế một mối quan hệ cộng tác có thể bảo trì. Cách làm này liên quan đến *Large Class*, *Feature Envy*, *Duplicate Code* và *Shotgun Surgery*, nhưng không lấy số phương thức hoặc số dòng làm tiêu chuẩn tự động để refactor.

Mục tiêu học tập:

- Đọc một lớp lớn để xác định **nhóm dữ liệu và hành vi có lý do thay đổi chung**.
- Chọn quan hệ thích hợp giữa lớp cũ và lớp mới: sở hữu, ủy quyền, điều phối hay dùng một dịch vụ chính sách.
- Xác định ranh giới của invariant, vòng đời, phụ thuộc và API để tránh trạng thái bị phân tán.
- Viết test bảo vệ hành vi trước/sau, xác minh việc tách lớp đem lại lợi ích thật.

## 1. Không bắt đầu bằng sơ đồ lớp: bắt đầu bằng lý do thay đổi

Một ứng dụng bán hàng có `CustomerAccount` quản lý tài khoản khách hàng. Sau nhiều lần bổ sung chức năng, lớp đó đồng thời xử lý trạng thái tài khoản, điểm thưởng, email/số điện thoại và tùy chọn nhận thông báo.

Hãy tưởng tượng hai yêu cầu được giao song song:

1. Nhóm loyalty thay đổi điều kiện cộng điểm và giới hạn điểm thưởng.
2. Nhóm communication bổ sung kênh thông báo mới, kiểm tra thông tin liên lạc và cách khách hàng bật/tắt kênh.

Nếu cả hai nhóm thường xuyên sửa cùng lớp `CustomerAccount`, đây là **bằng chứng về nhiều lý do thay đổi**. Tuy vậy, có một lớp chứa 20 phương thức không tự nó chứng minh có mùi mã; phương thức có thể cùng phục vụ một invariant thống nhất. Cần xem lịch sử thay đổi, lỗi thực tế, chỗ lặp kiểm tra và các caller trước khi chốt hướng tách.

Để ví dụ tự chứa, ta dùng quy tắc nghiệp vụ đơn giản:

| Quy tắc | Hành vi mong đợi |
| --- | --- |
| Trạng thái tài khoản | Mới tạo là `active`; gọi `suspend()` chuyển sang `suspended` |
| Điểm thưởng | Chỉ tài khoản `active` được cộng số điểm nguyên dương; tổng phải nằm trong miền số nguyên an toàn |
| Thông tin liên lạc | Email và điện thoại có thể vắng mặt (`null`); chuỗi được `trim()`, chuỗi chỉ gồm khoảng trắng bị từ chối |
| Tùy chọn nhận thông báo | Chỉ bật `email` khi có email; chỉ bật `sms` khi có điện thoại |
| Xóa thông tin liên lạc | Xóa email tự tắt kênh email; xóa điện thoại tự tắt kênh SMS |
| Tài khoản bị đình chỉ | Không đổi thông tin liên lạc, tùy chọn nhận thông báo hoặc cộng điểm; `canNotify` trả `false` |
| Giá trị còn lưu | `suspend()` không xóa email, điện thoại, điểm hoặc tùy chọn; tài khoản bị đình chỉ chỉ **không được gửi** |

Những quy tắc này là hợp đồng **của ví dụ**, không phải chuẩn cho mọi hệ thống. `normalizeContact` bên dưới chỉ loại bỏ khoảng trắng đầu/cuối và từ chối chuỗi rỗng; xác thực định dạng email, số điện thoại, sự đồng ý hợp lệ hoặc phân quyền thay đổi phải được xác định ở ranh giới phù hợp trong ứng dụng thật.

## 2. Trước khi tách: `CustomerAccount` gánh hai nhóm trách nhiệm

Các kiểu và hàm hỗ trợ được dùng chung cho cả hai phiên bản (TypeScript):

```ts
type AccountStatus = "active" | "suspended";
type NotificationChannel = "email" | "sms";

type CommunicationSnapshot = Readonly<{
  email: string | null;
  phone: string | null;
  emailEnabled: boolean;
  smsEnabled: boolean;
}>;

function normalizeContact(value: string | null): string | null {
  if (value === null) return null;

  const normalized = value.trim();
  if (normalized.length === 0) {
    throw new Error("EMPTY_CONTACT");
  }
  return normalized;
}
```

Phiên bản trước tách lớp:

```ts
class CustomerAccountBefore {
  private status: AccountStatus = "active";
  private points = 0;

  private email: string | null;
  private phone: string | null;
  private emailEnabled = false;
  private smsEnabled = false;

  constructor(
    readonly id: string,
    email: string | null,
    phone: string | null
  ) {
    this.email = normalizeContact(email);
    this.phone = normalizeContact(phone);
  }

  getStatus(): AccountStatus {
    return this.status;
  }

  getPoints(): number {
    return this.points;
  }

  getCommunicationSnapshot(): CommunicationSnapshot {
    return {
      email: this.email,
      phone: this.phone,
      emailEnabled: this.emailEnabled,
      smsEnabled: this.smsEnabled,
    };
  }

  addPoints(amount: number): void {
    this.requireActive();
    if (
      !Number.isSafeInteger(amount) ||
      amount <= 0 ||
      !Number.isSafeInteger(this.points + amount)
    ) {
      throw new Error("INVALID_POINTS");
    }
    this.points += amount;
  }

  changeEmail(nextEmail: string | null): void {
    this.requireActive();
    this.email = normalizeContact(nextEmail);
    if (this.email === null) this.emailEnabled = false;
  }

  changePhone(nextPhone: string | null): void {
    this.requireActive();
    this.phone = normalizeContact(nextPhone);
    if (this.phone === null) this.smsEnabled = false;
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    this.requireActive();
    if (channel === "email") {
      if (enabled && this.email === null) {
        throw new Error("EMAIL_REQUIRED");
      }
      this.emailEnabled = enabled;
      return;
    }
    if (enabled && this.phone === null) {
      throw new Error("PHONE_REQUIRED");
    }
    this.smsEnabled = enabled;
  }

  canNotify(channel: NotificationChannel): boolean {
    if (this.status !== "active") return false;
    if (channel === "email") {
      return this.emailEnabled && this.email !== null;
    }
    return this.smsEnabled && this.phone !== null;
  }

  suspend(): void {
    this.status = "suspended";
  }

  private requireActive(): void {
    if (this.status !== "active") {
      throw new Error("ACCOUNT_SUSPENDED");
    }
  }
}
```

Đây là code minh họa với kiểu đầu vào được TypeScript kiểm tra ở thời điểm biên dịch. Tại API nhận JSON không tin cậy, cần parse/validate `channel`, `enabled`, `email` và các loại dữ liệu trước khi gọi model. Một đối tượng không thể dùng `private` của TypeScript để thay thế toàn bộ kiểm soát truy cập hoặc ràng buộc ở database.

Trong lớp cũ, ba nhóm phần tử có thể phân tách bằng **reason to change**:

| Nhóm | Dữ liệu | Hành vi | Lý do thay đổi chủ yếu |
| --- | --- | --- | --- |
| Vòng đời tài khoản | `status` | `suspend`, `requireActive` | Chính sách khóa/mở tài khoản |
| Điểm thưởng | `points` | `addPoints`, `getPoints` | Quy tắc loyalty |
| Giao tiếp khách hàng | `email`, `phone`, `emailEnabled`, `smsEnabled` | `changeEmail`, `changePhone`, `setChannelEnabled`, kiểm tra khả năng gửi | Cách lưu liên hệ và tùy chọn kênh |

Điểm giao giữa các nhóm là **trạng thái tài khoản**: trước khi đổi kênh phải chắc chắn tài khoản đang `active`; dù trước đó kênh đã bật, tài khoản `suspended` không được nhận thông báo. Đây là một quy tắc phối hợp cần giữ khi thiết kế lớp mới. Nếu chuyển toàn bộ code giao tiếp mà quên điều kiện theo `status`, hành vi sẽ bị thay đổi.

## 3. Thiết kế mối quan hệ trước khi viết lớp mới

Ta chọn kỹ thuật **Extract Class** để chuyển nhóm giao tiếp sang `CommunicationSettings`. Không tách từng field một cách cơ học; chuyển **cả dữ liệu lẫn các hành vi bảo vệ chúng** vào cùng một lớp.

Quyết định thiết kế:

1. `CustomerAccount` **sở hữu** một `CommunicationSettings`. Khi tạo tài khoản, nó tạo đối tượng con; trong ví dụ, đối tượng con không được chia sẻ giữa nhiều tài khoản.
2. `CommunicationSettings` sở hữu email, điện thoại và hai cờ chọn kênh; nó bảo vệ quy tắc “bật kênh phải có phương thức liên lạc tương ứng” và “xóa thông tin phải tắt kênh”.
3. `CustomerAccount` tiếp tục sở hữu `status`, `points` và quy tắc chỉ tài khoản hoạt động mới được thay đổi. Nó làm **facade/đầu mối điều phối** cho caller.
4. Lời gọi theo một chiều: caller → `CustomerAccount` → `CommunicationSettings`. Đối tượng con **không giữ tham chiếu ngược** đến tài khoản.
5. Giữ các phương thức công khai cũ (`changeEmail`, `changePhone`, `setChannelEnabled`, `canNotify`, `getCommunicationSnapshot`). Việc tách lớp diễn ra phía sau API, giúp giới hạn thay đổi ở caller.

Sơ đồ quan hệ:

```mermaid
classDiagram
    class CustomerAccountAfter {
      -status: AccountStatus
      -points: number
      -communication: CommunicationSettings
      +changeEmail(email)
      +changePhone(phone)
      +setChannelEnabled(channel, enabled)
      +canNotify(channel)
      +addPoints(amount)
      +suspend()
    }
    class CommunicationSettings {
      -email: string|null
      -phone: string|null
      -emailEnabled: boolean
      -smsEnabled: boolean
      +changeEmail(email)
      +changePhone(phone)
      +setChannelEnabled(channel, enabled)
      +canNotify(channel)
      +snapshot()
    }
    CustomerAccountAfter "1" *-- "1" CommunicationSettings : owns
```

Ký hiệu hình thoi đặc biểu diễn **composition**: `CommunicationSettings` là phần nội tại của một tài khoản theo mô hình ví dụ. Khi lưu dữ liệu trong database, biểu diễn vật lý có thể là cùng bảng, bảng phụ hoặc JSON; sơ đồ quan hệ trong bộ nhớ không bắt buộc một cấu trúc bảng cụ thể.

**Ranh giới trách nhiệm đặc biệt quan trọng:** `CommunicationSettings` không cần biết tài khoản có bị đình chỉ không; nó chỉ quản lý cấu hình kênh và thông tin liên hệ. `CustomerAccount` kiểm tra trạng thái trước khi gọi đối tượng con, và kết hợp trạng thái với tùy chọn khi trả lời `canNotify`. Như vậy một quy tắc phối hợp nằm ở lớp điều phối, các quy tắc nội bộ nằm ở lớp sở hữu dữ liệu.

## 4. Sau khi tách: hai lớp cộng tác qua hành động có nghĩa

### 4.1. Lớp mới quản lý cấu hình giao tiếp

```ts
class CommunicationSettings {
  private email: string | null;
  private phone: string | null;
  private emailEnabled = false;
  private smsEnabled = false;

  constructor(email: string | null, phone: string | null) {
    this.email = normalizeContact(email);
    this.phone = normalizeContact(phone);
  }

  changeEmail(nextEmail: string | null): void {
    const normalized = normalizeContact(nextEmail);
    this.email = normalized;
    if (normalized === null) {
      this.emailEnabled = false;
    }
  }

  changePhone(nextPhone: string | null): void {
    const normalized = normalizeContact(nextPhone);
    this.phone = normalized;
    if (normalized === null) {
      this.smsEnabled = false;
    }
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    if (channel === "email") {
      if (enabled && this.email === null) {
        throw new Error("EMAIL_REQUIRED");
      }
      this.emailEnabled = enabled;
      return;
    }
    if (enabled && this.phone === null) {
      throw new Error("PHONE_REQUIRED");
    }
    this.smsEnabled = enabled;
  }

  canNotify(channel: NotificationChannel): boolean {
    if (channel === "email") {
      return this.emailEnabled && this.email !== null;
    }
    return this.smsEnabled && this.phone !== null;
  }

  snapshot(): CommunicationSnapshot {
    return {
      email: this.email,
      phone: this.phone,
      emailEnabled: this.emailEnabled,
      smsEnabled: this.smsEnabled,
    };
  }
}
```

Lớp này biết về liên hệ và tùy chọn, không biết về điểm thưởng hoặc trạng thái tài khoản. Các phương thức thay đổi cùng dữ liệu liên quan; khi thêm `push`, đội ngũ sẽ xem xét các quy tắc của chính `CommunicationSettings`. Tránh mở public setter cho từng field vì có thể làm caller bỏ qua ràng buộc xóa liên hệ phải tắt kênh.

Hàm `snapshot()` trả về một đối tượng mới, chỉ chứa primitive hoặc `null`, nên caller không thể sửa trực tiếp trạng thái bên trong bằng cách sửa snapshot. Nếu sau này snapshot chứa mảng, object lồng nhau hoặc `Date`, cần xem lại việc sao chép/phơi bày tham chiếu; `Readonly` chỉ bảo vệ ở mức kiểu TypeScript.

### 4.2. Lớp cũ giữ API và ủy quyền

```ts
class CustomerAccountAfter {
  private status: AccountStatus = "active";
  private points = 0;
  private readonly communication: CommunicationSettings;

  constructor(
    readonly id: string,
    email: string | null,
    phone: string | null
  ) {
    this.communication = new CommunicationSettings(email, phone);
  }

  getStatus(): AccountStatus {
    return this.status;
  }

  getPoints(): number {
    return this.points;
  }

  getCommunicationSnapshot(): CommunicationSnapshot {
    return this.communication.snapshot();
  }

  addPoints(amount: number): void {
    this.requireActive();
    if (
      !Number.isSafeInteger(amount) ||
      amount <= 0 ||
      !Number.isSafeInteger(this.points + amount)
    ) {
      throw new Error("INVALID_POINTS");
    }
    this.points += amount;
  }

  changeEmail(nextEmail: string | null): void {
    this.requireActive();
    this.communication.changeEmail(nextEmail);
  }

  changePhone(nextPhone: string | null): void {
    this.requireActive();
    this.communication.changePhone(nextPhone);
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    this.requireActive();
    this.communication.setChannelEnabled(channel, enabled);
  }

  canNotify(channel: NotificationChannel): boolean {
    return (
      this.status === "active" &&
      this.communication.canNotify(channel)
    );
  }

  suspend(): void {
    this.status = "suspended";
  }

  private requireActive(): void {
    if (this.status !== "active") {
      throw new Error("ACCOUNT_SUSPENDED");
    }
  }
}
```

Phần `addPoints`, `suspend`, `getPoints` và `getStatus` giữ nguyên ở lớp cũ. Các phương thức liên hệ đã được thu gọn thành lời gọi ủy quyền, đồng thời `CustomerAccountAfter` vẫn thực thi chính sách theo trạng thái. Không cần tạo một lớp “AccountManager” chỉ để chuyển tiếp mọi lời gọi: ở đây `CustomerAccountAfter` đang giữ một quy tắc phối hợp có thật.

### 4.3. Đọc một luồng gọi sau khi tách

Khi giao diện yêu cầu bật nhận email:

```mermaid
sequenceDiagram
    participant UI as Caller
    participant A as CustomerAccountAfter
    participant C as CommunicationSettings
    UI->>A: setChannelEnabled("email", true)
    A->>A: requireActive()
    alt tài khoản bị đình chỉ
        A-->>UI: throw ACCOUNT_SUSPENDED
    else tài khoản hoạt động
        A->>C: setChannelEnabled("email", true)
        C->>C: kiểm tra email tồn tại
        alt thiếu email
            C-->>A: throw EMAIL_REQUIRED
            A-->>UI: throw EMAIL_REQUIRED
        else có email
            C->>C: emailEnabled = true
            C-->>A: void
            A-->>UI: void
        end
    end
```

Giả sử email không tồn tại, cả phiên bản trước và sau đều ném `EMAIL_REQUIRED` và **không bật kênh**. Nếu tài khoản bị đình chỉ, lỗi `ACCOUNT_SUSPENDED` xuất hiện trước khi kiểm tra email. Thứ tự này cũng là một phần hành vi có thể cần giữ khi tái cấu trúc mã cũ.

Đối với `canNotify("email")`, lớp cũ kiểm tra trạng thái tài khoản và chỉ hỏi đối tượng con khi đang `active`. Đối tượng con chỉ đánh giá cấu hình của kênh. Đó là cách phân tách **chính sách cấp tài khoản** và **bất biến của cấu hình giao tiếp** mà không tạo tham chiếu vòng.

## 5. Kiểm chứng hợp đồng trước/sau bằng cùng một bộ test

Refactoring chỉ giữ hành vi khi cả **kết quả** lẫn **đường thay đổi trạng thái** được bảo toàn. Lời gọi `setChannelEnabled` có thể ném lỗi; `changeEmail(null)` phải tắt email; `suspend()` ngăn gửi mà không xóa tùy chọn. Nếu chỉ so sánh giá trị trả về `void` thì dễ bỏ sót khác biệt.

Với mã cũ chưa có test, nên ghi characterization test trước khi tách. Dưới đây là ví dụ Vitest. Giả định các kiểu, `CustomerAccountBefore` và `CustomerAccountAfter` từ các phần trước đã được khai báo trong cùng module test hoặc được import hợp lệ.

```ts
import { describe, expect, it } from "vitest";

for (const Account of [CustomerAccountBefore, CustomerAccountAfter]) {
  describe(Account.name, () => {
    it("bật email và giữ giá trị liên hệ đã chuẩn hóa", () => {
      const account = new Account("cust-1", "  a@example.com  ", null);
      account.setChannelEnabled("email", true);

      expect(account.canNotify("email")).toBe(true);
      expect(account.canNotify("sms")).toBe(false);
      expect(account.getCommunicationSnapshot()).toEqual({
        email: "a@example.com",
        phone: null,
        emailEnabled: true,
        smsEnabled: false,
      });
    });

    it("không bật SMS khi thiếu điện thoại", () => {
      const account = new Account("cust-2", null, null);
      expect(() => account.setChannelEnabled("sms", true))
        .toThrow("PHONE_REQUIRED");
      expect(account.getCommunicationSnapshot().smsEnabled).toBe(false);

      account.changePhone(" 0901234567 ");
      account.setChannelEnabled("sms", true);
      expect(account.canNotify("sms")).toBe(true);
      expect(account.getCommunicationSnapshot().phone).toBe("0901234567");
    });

    it("xóa email cũng tắt kênh email", () => {
      const account = new Account("cust-3", "a@example.com", null);
      account.setChannelEnabled("email", true);
      account.changeEmail(null);

      expect(account.canNotify("email")).toBe(false);
      expect(account.getCommunicationSnapshot()).toMatchObject({
        email: null,
        emailEnabled: false,
      });
    });

    it("đầu vào liên hệ sai không làm mất dữ liệu cũ", () => {
      const account = new Account("cust-4", "a@example.com", null);
      expect(() => account.changeEmail("   ")).toThrow("EMPTY_CONTACT");
      expect(account.getCommunicationSnapshot().email)
        .toBe("a@example.com");
    });

    it("đình chỉ chặn thao tác và gửi, vẫn giữ tùy chọn", () => {
      const account = new Account("cust-5", "a@example.com", null);
      account.setChannelEnabled("email", true);
      account.addPoints(7);
      account.suspend();

      expect(account.getStatus()).toBe("suspended");
      expect(account.getPoints()).toBe(7);
      expect(account.canNotify("email")).toBe(false);
      expect(account.getCommunicationSnapshot().emailEnabled).toBe(true);
      expect(() => account.changeEmail("new@example.com"))
        .toThrow("ACCOUNT_SUSPENDED");
      expect(() => account.setChannelEnabled("email", false))
        .toThrow("ACCOUNT_SUSPENDED");
      expect(() => account.addPoints(1)).toThrow("ACCOUNT_SUSPENDED");
    });

    it("không chấp nhận điểm sai hoặc vượt miền số nguyên an toàn", () => {
      const account = new Account("cust-6", null, null);
      expect(() => account.addPoints(0)).toThrow("INVALID_POINTS");
      account.addPoints(Number.MAX_SAFE_INTEGER);
      expect(() => account.addPoints(1)).toThrow("INVALID_POINTS");
      expect(account.getPoints()).toBe(Number.MAX_SAFE_INTEGER);
    });

    it("snapshot không cho sửa trạng thái nội bộ", () => {
      const account = new Account("cust-7", "a@example.com", null);
      const snapshot = account.getCommunicationSnapshot();
      (snapshot as { email: string | null }).email = "other@example.com";

      expect(account.getCommunicationSnapshot().email)
        .toBe("a@example.com");
    });
  });
}
```

Bộ test trên có cùng kỳ vọng cho hai cách tổ chức mã. Nó kiểm tra một số tình huống đại diện: có/thiếu phương thức liên lạc, đổi liên hệ, lỗi trước khi cập nhật, quyền thay đổi khi đình chỉ và trạng thái điểm thưởng. Với các lớp đang tồn tại thật, bổ sung ca để kiểm tra API công khai, serialize/deserialize, các tác vụ bất đồng bộ và caller được ảnh hưởng.

**Giới hạn của kiểm chứng:** Bộ ca này không chứng minh hai phiên bản tương đương với mọi loại giá trị JavaScript hoặc mọi tình huống tích hợp. Test chưa kiểm tra permission, nhiều yêu cầu đồng thời và dữ liệu lịch sử. Đó là ranh giới cần đánh giá khi triển khai trong hệ thống thực tế; không nên tự mở rộng chức năng khi mục tiêu chỉ là Extract Class.

### Đối chiếu trên ba trục

| Trục | Trước | Sau | Cách kiểm chứng |
| --- | --- | --- | --- |
| **Trách nhiệm** | `CustomerAccountBefore` chứa quy tắc points, account và communication | `CommunicationSettings` nắm quy tắc liên hệ/kênh; `CustomerAccountAfter` điều phối trạng thái và points | Xem nhóm field và method thường phải đổi cùng nhau |
| **Phụ thuộc** | Mọi caller phụ thuộc vào một lớp ôm nhiều chi tiết | Caller vẫn dùng `CustomerAccountAfter`; lớp này dùng `CommunicationSettings` một chiều | Kiểm tra dependency graph, public API và những nơi phải import |
| **Trạng thái** | Email, phone, flags và trạng thái tài khoản cùng trong lớp | Communication data nằm trong đối tượng con, account giữ trạng thái | Test snapshot, bất biến và khả năng thay đổi |
| **Hành vi** | Đình chỉ chặn thay đổi và thông báo, giữ flags | Không đổi | Chạy cùng characterization tests |
| **Lỗi** | `ACCOUNT_SUSPENDED`, `EMAIL_REQUIRED`, `PHONE_REQUIRED`, `EMPTY_CONTACT` | Không đổi với input thuộc hợp đồng | Test negative path và thứ tự kiểm tra |

## 6. Sáu quyết định thiết kế quan trọng khi tách lớp

### 6.1. Ai sở hữu dữ liệu?

Trong phương án trên, `CommunicationSettings` là **nguồn sự thật duy nhất** cho email, điện thoại và hai cờ. `CustomerAccountAfter` không giữ bản sao `emailEnabled` để “truy cập nhanh”. Nếu cùng một cờ được lưu ở cả hai lớp, bất cứ thao tác nào cũng phải đồng bộ hai nguồn dữ liệu. Lỗi cập nhật một nơi tạo ra trạng thái bất nhất, dễ dẫn đến Shotgun Surgery khi bổ sung kênh.

Ranh giới được xác định theo **quy tắc bảo vệ dữ liệu**: vì xóa email kéo theo tắt kênh email, hai phần này nên nằm gần nhau. Ngược lại, `status` do tài khoản sở hữu vì nó ảnh hưởng không chỉ communication mà còn cả điểm thưởng, khả năng đăng nhập hoặc các use case tài khoản khác.

### 6.2. Hướng phụ thuộc nào hợp lý?

`CustomerAccountAfter` gọi `CommunicationSettings`; đối tượng con không gọi ngược `account.getStatus()`. Nếu hai lớp liên tục cần dữ liệu nội bộ của nhau, đó có thể là dấu hiệu chia ranh giới sai hoặc đặt quy tắc phối hợp sai chỗ.

Một thiết kế có tham chiếu hai chiều `account.communication.account` có thể gây phức tạp ở vòng đời đối tượng, kiểm thử, serialize và kiểm soát thứ tự gọi. Không phải tham chiếu vòng luôn sai, nhưng cần lý do cụ thể. Trong ví dụ, truyền quyền kiểm tra trạng thái qua lớp cũ đơn giản hơn.

### 6.3. Có nên cho caller gọi lớp mới trực tiếp?

API ví dụ **không công khai** đối tượng `CommunicationSettings`. Nhờ vậy, caller không thể gọi `settings.setChannelEnabled()` để bỏ qua `requireActive`. Đổi lại, lớp cũ giữ vài phương thức ủy quyền ngắn; các phương thức này có mục đích là bảo vệ điều kiện cấp tài khoản và giữ hợp đồng cũ.

Nếu một use case hoàn toàn độc lập với tài khoản và được phép thay đổi communication ngoài ranh giới account, có thể cần thiết kế service hoặc aggregate riêng. Khi ấy không chỉ là Extract Class nội bộ: phải cân nhắc quyền, ràng buộc nghiệp vụ, transaction và hợp đồng lưu dữ liệu.

### 6.4. Vòng đời của lớp mới là gì?

Ở đây mỗi `CustomerAccountAfter` tạo đúng một `CommunicationSettings`. Đối tượng con tồn tại cùng tài khoản. Không nên dùng một singleton hoặc chia sẻ cùng một instance cho nhiều khách hàng, vì đó là dữ liệu **riêng của từng khách hàng**. Khi khôi phục từ DB, cần tái tạo configuration đúng cho từng account, kể cả các flag bật/tắt.

Nếu phần được tách chỉ chứa **quy tắc không trạng thái** (ví dụ `LoyaltyPointsPolicy.calculateBonus()`), đối tượng chính có thể dùng một policy dùng chung. Composition 1–1 của ví dụ không phải mẫu bắt buộc cho mọi Extract Class.

### 6.5. Quy tắc nào nằm ở lớp điều phối, quy tắc nào nằm ở lớp mới?

Hãy hỏi “Quy tắc này cần biết dữ liệu của ai?”:

- “Không bật SMS nếu chưa có điện thoại” cần dữ liệu do `CommunicationSettings` sở hữu, nên đặt ở đó.
- “Tài khoản bị đình chỉ không được đổi cấu hình” cần `status` do `CustomerAccountAfter` sở hữu, nên account kiểm tra trước lời gọi.
- “Có nên thực sự gửi email lúc này không?” cần cả hai, nên `CustomerAccountAfter.canNotify` phối hợp hai điều kiện.

Nếu sau này yêu cầu phụ thuộc lịch sử consent, ưu tiên pháp lý, múi giờ và campaign, hãy xem có nên tạo chính sách chuyên trách. Không dồn mọi quy tắc mới về một class “tiện sẵn”.

### 6.6. Ai chịu trách nhiệm lưu trữ và tích hợp ngoài?

Trong ví dụ, cả hai lớp là model trong bộ nhớ. Không lớp nào trực tiếp gọi database, SMS gateway hay email provider. Application service có thể nạp account, gọi hành động nghiệp vụ rồi lưu trạng thái qua repository.

Nếu hệ thống đang lưu email, phone và flags trong cùng một record phẳng, việc Extract Class **không bắt buộc phải thay schema ngay**. Adapter/repository có thể ánh xạ từ record phẳng sang `CustomerAccountAfter` và `CommunicationSettings`; việc thay schema là một quyết định riêng. Không thêm persistence vào `CommunicationSettings` chỉ vì chuyển field sang lớp mới.

## 7. Các kiểu cộng tác khác: khi nào không nên dùng composition?

**Extract Class không đồng nghĩa mọi trường hợp đều thành quan hệ composition.** Chọn hình thức theo trách nhiệm, quyền sở hữu và vòng đời:

| Tình huống | Quan hệ khả dĩ | Câu hỏi để quyết định |
| --- | --- | --- |
| Thông tin liên lạc là phần nội tại của một tài khoản | **Composition**: account sở hữu communication | Có thể chia sẻ instance? Ai kiểm soát thay đổi và tạo/hủy? |
| Tính mức thưởng theo bảng chính sách chung, không chứa dữ liệu từng tài khoản | **Dependency vào policy/service**: account hoặc application service gọi policy | Quy tắc có dùng chung, thay thế độc lập, không cần state riêng không? |
| Đối tượng mới phải được truy vấn và cập nhật độc lập bởi nghiệp vụ khác | **Association hoặc aggregate riêng** | Có identity, transaction, permission và vòng đời độc lập không? |
| Việc đổi cấu hình cần gọi email/SMS gateway hoặc tích hợp đồng bộ | **Application service/adapter phối hợp** | I/O và retry nên thuộc lớp nghiệp vụ hay lớp điều phối? |
| Chỉ gom vài field truyền giữa các hàm, không có quy tắc thay đổi | **Value object/DTO** | Dữ liệu có cần hành vi, hay một giá trị bất biến đã đủ? |

Một nhầm lẫn thường gặp là dùng **inheritance** để tách Large Class: tạo `CustomerAccount extends CommunicationSettings`. Quan hệ “tài khoản **là một loại** cấu hình giao tiếp” không đúng về mặt khái niệm. Trong trường hợp này, composition diễn tả tốt hơn “tài khoản **có một** cấu hình giao tiếp”. Chỉ chọn kế thừa khi có một quan hệ thay thế (is-a) thực sự hợp lệ theo hợp đồng và hệ phân cấp có giá trị.

### Những cách tách lớp dễ thất bại

**1. Chuyển dữ liệu, để quy tắc ở lớp cũ.** Ví dụ, chuyển `emailEnabled` sang `CommunicationSettings` nhưng `CustomerAccountAfter` vẫn tự đọc email và cờ để quyết định bật/tắt. Khi ấy lớp mới gần như chỉ là một túi getter/setter; sự hiểu biết về bất biến vẫn nằm ở lớp cũ, tăng số lời gọi mà chưa giải quyết vấn đề.

**2. Hai nơi giữ cùng một trạng thái.** Account và communication đều giữ `phone`; khi người dùng đổi số, chỉ một lớp cập nhật. Điều này tạo “hai nguồn sự thật” và có thể làm gửi thông báo sai đích.

**3. Hai lớp gọi vòng quanh nhau.** `CommunicationSettings` cần `account.isActive()`, trong khi account lại gọi `settings.setChannelEnabled()`. Một quy tắc phối hợp đơn giản có thể bị chia giữa hai lớp, khó test và khó hiểu thứ tự lỗi. Trong ví dụ, account thực thi điều kiện trạng thái trước khi giao trách nhiệm con.

**4. Cho caller bỏ qua facade.** Nếu `account.getCommunicationSettings()` trả về đối tượng nội bộ có phương thức sửa, người dùng có thể trực tiếp bật SMS khi tài khoản bị đình chỉ. Tách lớp đã làm mất quy tắc bảo vệ trạng thái ở lớp cũ.

**5. Bị cuốn theo số dòng.** Tách một phương thức 20 dòng khỏi lớp 400 dòng có thể chưa giải quyết lý do thay đổi nếu phần còn lại vẫn cần hiểu mọi quy tắc. Ngược lại, một lớp 300 dòng nhưng tập trung quản lý một invariant lớn có thể vẫn có tính cố kết tốt.

**6. Tách cả chính sách và tích hợp trong cùng một lần sửa.** Đổi từ thông báo đồng bộ sang event bất đồng bộ, sửa schema DB và tách `CommunicationSettings` đồng thời sẽ làm rất khó phân biệt bug do refactoring với thay đổi hành vi. Nên chia thành các bước kiểm chứng độc lập khi có thể.

## 8. Quy trình di chuyển an toàn trong hệ thống đang chạy

Đây là trình tự gợi ý cho một lần Extract Class có nhiều caller:

1. **Khoanh vùng hành vi cũ.** Ghi lại public methods, lỗi, invariant, trạng thái khi thao tác thất bại, dữ liệu được lưu và tất cả đường gọi. Với code chưa có test, viết characterization tests cho các ca tiêu biểu trước.
2. **Nhóm theo lý do thay đổi.** Đánh dấu field và method liên quan trực tiếp đến communication, xác định nơi bắt buộc biết `status`. Tìm thay đổi thực tế trong lịch sử để kiểm tra đây là nhóm trách nhiệm có ý nghĩa.
3. **Vẽ sơ đồ sở hữu và lời gọi.** Chọn một owner cho mỗi field, vòng đời cho object mới, API cần giữ, hướng phụ thuộc và chỗ kiểm tra điều kiện giao thoa.
4. **Tạo lớp mới ở phạm vi nội bộ.** Chuyển lần lượt dữ liệu và hành vi bảo vệ dữ liệu sang `CommunicationSettings`. Giữ lỗi, điều kiện, thứ tự kiểm tra, các giá trị mặc định và cách chuẩn hóa như cũ.
5. **Biến phương thức cũ thành điểm ủy quyền.** Thay `changeEmail`, `changePhone` và `setChannelEnabled` bằng lời gọi đến lớp mới, nhưng giữ `requireActive` ở account. Với `canNotify`, account vẫn kết hợp điều kiện `status`.
6. **Xóa trạng thái và đường code đã thay thế.** Không để bản sao cờ trong account hoặc những helper không còn caller. Kiểm tra import và tất cả đường ghi/đọc; tránh dữ liệu có hai owner.
7. **Chạy kiểm chứng theo phạm vi thay đổi.** Chạy unit tests và integration tests được phép, so sánh snapshot và hành vi lỗi. Kiểm tra serialization, repository mapping, log/event và các caller bị ảnh hưởng; không tuyên bố toàn bộ hệ thống tương đương chỉ từ vài ca unit test.
8. **Đánh giá mức cải thiện.** Đếm nơi cần sửa khi thêm một kênh, xem module nào phải biết chi tiết liên hệ, chi phí test, độ phức tạp phụ thuộc và kết quả review. Nếu xuất hiện vòng phụ thuộc hoặc phải chuyển cả dữ liệu qua lại, xem lại ranh giới.

Ví dụ **chuyển dữ liệu từ bản ghi phẳng** (mô tả, không phải phần triển khai ở trên):

```text
Record đang lưu:
  customer_id
  status
  points
  email
  phone
  email_enabled
  sms_enabled

Repository mapper:
  Record -> CustomerAccountAfter
          -> CommunicationSettings (thành phần nội tại)

Khi lưu:
  CustomerAccountAfter -> snapshot phù hợp
                       -> record phẳng hiện hành
```

Hàm khởi tạo ba tham số trong ví dụ đặt hai cờ mặc định `false`. Vì vậy, **không thể** dùng nguyên constructor đó để khôi phục một tài khoản đang có `emailEnabled = true` từ database: làm vậy sẽ thay đổi hành vi. Hệ thống thực cần một cơ chế rehydrate/factory nội bộ có kiểm tra dữ liệu lịch sử, hoặc ánh xạ trạng thái qua constructor/method chuyên trách. Cũng cần thận trọng khi khôi phục tài khoản `suspended`: không được gọi các phương thức public yêu cầu `active` để lắp lại dữ liệu cũ. Thiết kế vòng đời khôi phục là một phần của hợp đồng persistence và phải có test riêng.

Nếu dữ liệu lịch sử chứa trạng thái không hợp lệ (ví dụ `smsEnabled=true` nhưng `phone=null`), không tự ý sửa silently trong quá trình Extract Class. Xác nhận chính sách với người sở hữu nghiệp vụ: khắc phục dữ liệu một lần, từ chối tải hoặc cơ chế tương thích tạm thời; sau đó viết test cho quyết định đó.

### Phân biệt cấu trúc mã với giao dịch

Trong ví dụ, `changeEmail(null)` đồng thời xóa email và tắt cờ email trong bộ nhớ. Nếu account được nhiều request đọc/ghi đồng thời, việc thêm lớp mới **không** tự giải quyết lost update, lock hoặc thời điểm commit. Nếu `canNotify` được gọi trước khi một yêu cầu khác đình chỉ account, có thể cần kiểm tra lại tại bước gửi hoặc một quy trình nghiệp vụ bảo đảm phù hợp. Những vấn đề này thuộc transaction, application service và cách tích hợp ngoài, không thể giải quyết bằng việc tăng số lớp.

## 9. Đánh giá bằng bằng chứng thay vì chỉ số lớp

Một số chỉ số có thể giúp định hướng điều tra:

| Tín hiệu | Cách đọc hợp lý | Giới hạn |
| --- | --- | --- |
| Số field/phương thức tăng nhanh | Có thể xuất hiện nhiều nhóm trách nhiệm | Không có ngưỡng số dòng/phương thức đúng cho mọi dự án |
| Lịch sử commit thường sửa cả points và communication | Có thể là coupling giữa trách nhiệm hoặc do cùng yêu cầu sản phẩm | Cần đọc ngữ cảnh commit, không suy diễn chỉ từ file |
| Lỗi lặp lại do thiếu kiểm tra email/SMS ở nhiều nơi | Bằng chứng đáng chú ý về quy tắc phân tán | Xác minh root cause trước khi kết luận |
| LCOM/cohesion cho thấy method ít dùng chung field | Gợi ý nhóm method có thể tách | Chỉ số không hiểu ngữ nghĩa nghiệp vụ và cách điều phối |
| Nhiều nơi import `CommunicationSettings` sau khi tách | Có thể đã mở rộng phạm vi phụ thuộc ngoài ý muốn | Nếu đối tượng con có API độc lập hợp lệ, điều này chưa chắc sai |
| Thêm kênh mới cần sửa nhiều lớp khác nhau | Có thể có Shotgun Surgery hoặc trách nhiệm chia sai | Một use case đa tầng hợp lệ vẫn cần sửa nhiều nơi |

Một **refactoring thành công** không được định nghĩa là số dòng của `CustomerAccount` giảm nhiều nhất. Dấu hiệu có giá trị hơn là chính sách kênh được sửa/test trong phạm vi rõ ràng, bất biến không còn bị nhân đôi, các lớp không phụ thuộc vòng và việc thay đổi có phạm vi dự đoán được.

## 10. Bài tập thiết kế và thảo luận

**Tình huống A — kênh mới.** Sản phẩm thêm thông báo qua ứng dụng (`push`) và cần kiểm tra device token trước khi bật. Bạn đặt field/token và quy tắc bật kênh ở đâu? `CustomerAccountAfter` nên thay đổi thế nào?

Gợi ý: token và quy tắc nội bộ của kênh thuộc cụm communication; account vẫn giữ chặn theo `status` và API điều phối. Xác nhận thêm kênh có đòi hỏi thay hợp đồng public, lưu dữ liệu và kiểm thử thông báo ngoài hay không. Không nhất thiết tạo một subclass cho từng kênh nếu chỉ có một số ít nhánh và tính mở rộng chưa mang lại lợi ích.

**Tình huống B — gọi trực tiếp lớp mới.** Một developer muốn xuất `account.communication` công khai để controller có thể gọi `setChannelEnabled` mà không qua account. Điều gì có thể xảy ra?

Gợi ý: controller có thể bỏ qua `requireActive`, làm mất chính sách đình chỉ. Nếu muốn API trực tiếp, cần thiết kế lại quyền sở hữu và cơ chế thực thi điều kiện thay vì chỉ mở field.

**Tình huống C — nâng cấp data model.** Sau khi tách lớp, bản ghi lưu trữ vẫn phẳng. Người viết mapper tạo `CustomerAccountAfter` chỉ bằng `id`, `email`, `phone`, bỏ qua flag cũ. Những tài khoản trước đó đã bật email sẽ ra sao?

Gợi ý: flag bị reset về `false`. Đây là thay đổi hành vi nghiêm trọng dù các unit test cho tài khoản mới có thể vẫn chạy tốt. Cần rehydrate đúng trạng thái và có test với record lịch sử.

**Tình huống D — hai nhóm đổi cùng lúc.** Marketing muốn “đình chỉ tài khoản vẫn gửi email pháp lý bắt buộc”. Phải sửa `CommunicationSettings.canNotify` hay `CustomerAccountAfter.canNotify`?

Gợi ý: đây là thay đổi chính sách kết hợp **loại thông báo** và **trạng thái tài khoản**. Cần xác định khác biệt giữa thông báo marketing và thông báo bắt buộc trước khi sửa. Có thể cần một policy hay tham số use case riêng ở lớp điều phối; đừng làm `CommunicationSettings` âm thầm hiểu toàn bộ quy tắc pháp lý hoặc bỏ điều kiện đình chỉ trên mọi loại thông báo.

**Tình huống E — không cần tách.** Lớp `OrderTotal` có 15 phương thức nhỏ, cùng xử lý làm tròn và bất biến tiền tệ, không có I/O và luôn thay đổi cùng nhau. Có phải Large Class không?

Gợi ý: không thể quyết định bằng số phương thức. Nếu một trách nhiệm thống nhất đang được bảo vệ tốt và tách ra tạo chuyển dữ liệu qua lại, chưa có bằng chứng đủ mạnh để refactor.

## 11. Checklist review quan hệ cộng tác

- Các field được chuyển có **một owner duy nhất** và được bảo vệ bởi những hành vi phù hợp chưa?
- Quy tắc cần trạng thái từ **cả hai lớp** nằm ở một nơi điều phối dễ tìm chưa?
- Hướng gọi có rõ ràng, có phát sinh back-reference hoặc vòng phụ thuộc không?
- Vòng đời lớp mới là composition, shared service hay đối tượng độc lập? Lựa chọn đó có phù hợp ngữ nghĩa dữ liệu không?
- Caller có còn sử dụng API cũ cần giữ? Có ai có thể bỏ qua kiểm tra bằng cách lấy trực tiếp mutable object không?
- Hành vi lỗi, thứ tự kiểm tra, dữ liệu trả về và trạng thái sau thao tác thất bại có được đối chiếu bằng test không?
- Dữ liệu đang lưu, mapper, migration và cập nhật đồng thời đã được xem xét ở đúng phạm vi chưa?
- Việc tách lớp có giảm lý do phải thay đổi cùng một chỗ, giảm chi phí test và giúp cô lập hiểu biết nghiệp vụ không?

**Điểm cần nhớ:** Sau khi tách một Large Class, đừng chỉ kiểm tra “đã có lớp mới”. Hãy đọc **quan hệ cộng tác**: lớp cũ giữ vai trò gì, lớp mới sở hữu dữ liệu và quy tắc nào, hai lớp phụ thuộc theo hướng nào và ai chịu trách nhiệm những điều kiện cần cả hai. Khi các câu trả lời rõ ràng, test bảo vệ hành vi và cấu trúc mới giảm gánh nặng sửa đổi theo bằng chứng thực tế, Extract Class mới tạo ra giá trị bảo trì.
