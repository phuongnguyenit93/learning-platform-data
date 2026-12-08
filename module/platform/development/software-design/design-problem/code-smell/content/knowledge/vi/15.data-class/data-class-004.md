# Đóng gói trạng thái để bảo vệ dữ liệu hợp lệ

**Data Class** (lớp chủ yếu chứa dữ liệu) là một code smell cần khảo sát khi một đối tượng có nhiều trường, getter/setter nhưng **các quy tắc quyết định dữ liệu được thay đổi ra sao lại nằm rải rác trong những lớp khác**. Nó có thể dẫn tới *Feature Envy* (service xử lý sâu dữ liệu của đối tượng khác), *Duplicate Code* (nhiều caller lặp kiểm tra), hoặc *Shotgun Surgery* (đổi một bất biến phải sửa nhiều nơi).

Điều quan trọng: **không phải mọi lớp chỉ chứa dữ liệu đều sai**. DTO, response schema, record nhập/xuất, dữ liệu cho phân tích hoặc cấu trúc trung gian của persistence có thể được thiết kế đúng mục đích dù không có phương thức nghiệp vụ. Vấn đề xuất hiện khi một object **được kỳ vọng đại diện cho trạng thái miền nghiệp vụ**, nhưng lại cho phép các caller tạo trạng thái không hợp lệ.

Trong chương **Lớp chỉ chứa dữ liệu** của học phần Code Smell, bài học tập trung vào việc đưa **trách nhiệm bảo vệ bất biến** về đúng đối tượng, thay vì chỉ thêm `private`, getter và setter cho đẹp hình thức. Trước khi refactor cần tìm bằng chứng qua ngữ cảnh nghiệp vụ, test, các đường ghi và chi phí bảo trì, không áp dụng quy tắc máy móc rằng mọi dữ liệu đều phải trở thành một entity hướng đối tượng.

Sau bài này, bạn có thể:

- Xác định bất biến liên trường và các chuyển trạng thái hợp lệ.
- Phát hiện đường ghi có thể vượt qua validation, kể cả khi trường đã được đánh dấu `private`.
- Thiết kế API theo **hành động nghiệp vụ** thay cho setter cho từng field.
- Tách trách nhiệm giữa domain object, application service, DTO và database.
- Kiểm chứng rằng refactoring giữ nguyên hành vi được phép và chủ động chặn trạng thái sai.

## 1. Nhận diện trách nhiệm bị đặt xa dữ liệu

Xem một object đại diện cho kho ghế của sự kiện:

```ts
type InventoryStatus = "open" | "closed";

class SeatInventoryData {
  held = 0;
  sold = 0;
  status: InventoryStatus = "open";

  constructor(public capacity: number) {}
}
```

Object có đủ dữ liệu để biết còn bao nhiêu ghế. Nhưng không có cơ chế nào ngăn:

```ts
const inventory = new SeatInventoryData(10);
inventory.held = 12;       // Giữ nhiều hơn tổng số ghế.
inventory.sold = -3;       // Số ghế đã bán không thể âm.
inventory.status = "closed";
inventory.held += 1;      // Vẫn có thể đổi số ghế sau khi đóng.
```

Một service bên ngoài có thể thêm kiểm tra trước khi ghi, nhưng **caller khác vẫn có thể ghi trực tiếp**. Nếu controller, cron job và handler cùng biết cách cập nhật `held` hoặc `sold`, quy tắc bị phân tán; mỗi nơi có thể quên một điều kiện hoặc cập nhật theo thứ tự khác nhau.

Có thể nhận diện vấn đề bằng ba câu hỏi:

1. **Đối tượng phải luôn đúng điều gì?** Ví dụ số ghế giữ và đã bán không được vượt sức chứa.
2. **Ai có thể thay đổi điều đó?** Mọi caller có getter/setter tự do, hay chỉ các hành động đã kiểm tra hợp lệ?
3. **Một quy tắc đổi phải sửa ở đâu?** Có một chủ thể duy nhất chịu trách nhiệm, hay phải rà soát nhiều service?

| Dấu hiệu quan sát được | Nguy cơ cần kiểm chứng | Bằng chứng hữu ích |
| --- | --- | --- |
| `setHeld` và `setSold` được gọi riêng từ nhiều nơi | Trạng thái trung gian hoặc cuối cùng không hợp lệ | Call sites, đường lỗi, test |
| Service đọc nhiều field của `SeatInventoryData` để tự quyết định | Có thể là *Feature Envy* và trách nhiệm đặt sai chỗ | Sơ đồ use case, lịch sử thay đổi |
| Cùng điều kiện `held + sold <= capacity` lặp trong controller và job | Dễ phân kỳ khi chính sách đổi | Tìm biến thể điều kiện, bug report |
| Phương thức có thể sửa trực tiếp `status` | Bỏ qua quy tắc chuyển trạng thái | Test trạng thái, lỗi trong vận hành |
| DTO chỉ có field để trả về API | Chưa có dấu hiệu sai thiết kế | Xác định đây là transport object hay domain object |

Một mùi mã không phải kết luận chắc chắn. Nếu đó chỉ là bản sao dữ liệu để hiển thị, thuộc tính công khai có thể phù hợp. Nếu đây là **nguồn trạng thái nghiệp vụ đáng tin cậy**, cần chủ động bảo vệ các bất biến.

## 2. Định nghĩa bất biến và vòng đời trước khi viết lại lớp

Ví dụ tiếp tục dùng kho ghế sự kiện với các quy tắc **giả định cho bài học**:

1. `capacity` là số nguyên dương an toàn của JavaScript, cố định trong vòng đời instance.
2. `held` và `sold` là số nguyên không âm.
3. **Bất biến tổng:** `held + sold <= capacity`. Số ghế còn có thể giữ là `capacity - held - sold`.
4. Kho mở (`open`) cho phép giữ `holdSeats(n)`, xác nhận giữ thành bán `confirmHeld(n)` và giải phóng ghế đang giữ `releaseHeld(n)`, với `n` là số nguyên dương.
5. Không thể giữ nhiều hơn số ghế còn trống; không thể xác nhận hoặc giải phóng nhiều hơn số ghế đang giữ.
6. Chỉ được đóng kho (`close()`) khi không còn ghế đang giữ. Khi đã `closed`, không có thao tác chỉnh sửa hoặc mở lại trong ví dụ.
7. Một thao tác không hợp lệ phải **ném lỗi và giữ nguyên trạng thái**; không cập nhật một nửa rồi ném lỗi.

Đây không phải mô hình đặt vé hoàn chỉnh: ví dụ không có ID cho từng lượt giữ, hết hạn giữ ghế, hoàn tiền, hủy vé hay nhiều người cùng đặt. Hệ thống thật cần xác định những use case đó trước khi xây dựng mô hình triển khai.

| Khái niệm | Ví dụ | Người sở hữu |
| --- | --- | --- |
| **Tiền điều kiện** | `holdSeats(2)` yêu cầu trạng thái `open` và đủ chỗ | Hành động `holdSeats` |
| **Bất biến** | `held + sold <= capacity` sau mọi thao tác thành công | `SeatInventory` |
| **Hậu điều kiện** | `confirmHeld(2)` giảm held 2 và tăng sold 2 | Hành động `confirmHeld` |
| **Chuyển trạng thái** | `open → closed` chỉ khi held bằng 0 | `close` |
| **Ràng buộc xuyên request** | Hai request không được cùng giữ vượt sức chứa | Transaction / concurrency boundary |

Điểm cuối rất quan trọng: một object đúng trong bộ nhớ **không tự giải quyết tranh chấp đồng thời ở database**. Chúng ta sẽ phân biệt hai cấp bảo vệ ở phần sau.

## 3. Trước refactoring: hành vi nằm trong các hàm ngoài object

Để làm rõ rủi ro, giả sử các nhóm đã viết những hàm nghiệp vụ tương đối đầy đủ, nhưng object vẫn để tất cả field có thể sửa từ bên ngoài. Ta bổ sung các helper kiểm tra:

```ts
function requirePositiveSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("INVALID_SEAT_COUNT");
  }
}

function requireOpen(status: InventoryStatus): void {
  if (status !== "open") {
    throw new Error("INVENTORY_CLOSED");
  }
}

type InventorySnapshot = Readonly<{
  capacity: number;
  held: number;
  sold: number;
  available: number;
  status: InventoryStatus;
}>;

class SeatInventoryBefore {
  held = 0;
  sold = 0;
  status: InventoryStatus = "open";

  constructor(public capacity: number) {
    requirePositiveSeats(capacity);
  }
}

function holdSeatsBefore(inventory: SeatInventoryBefore, seats: number): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  const available = inventory.capacity - inventory.held - inventory.sold;
  if (seats > available) {
    throw new Error("NOT_ENOUGH_SEATS");
  }
  inventory.held += seats;
}

function confirmHeldBefore(
  inventory: SeatInventoryBefore,
  seats: number
): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  if (seats > inventory.held) {
    throw new Error("NOT_ENOUGH_HELD_SEATS");
  }
  inventory.held -= seats;
  inventory.sold += seats;
}

function releaseHeldBefore(
  inventory: SeatInventoryBefore,
  seats: number
): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  if (seats > inventory.held) {
    throw new Error("NOT_ENOUGH_HELD_SEATS");
  }
  inventory.held -= seats;
}

function closeInventoryBefore(inventory: SeatInventoryBefore): void {
  requireOpen(inventory.status);
  if (inventory.held !== 0) {
    throw new Error("UNRESOLVED_HOLDS");
  }
  inventory.status = "closed";
}

function snapshotBefore(inventory: SeatInventoryBefore): InventorySnapshot {
  return {
    capacity: inventory.capacity,
    held: inventory.held,
    sold: inventory.sold,
    available: inventory.capacity - inventory.held - inventory.sold,
    status: inventory.status,
  };
}
```

Những hàm trên có thể đúng khi được gọi theo hợp đồng. Vấn đề là **không có gì bắt buộc mọi đường ghi phải đi qua chúng**:

```ts
const data = new SeatInventoryBefore(10);
holdSeatsBefore(data, 4);
confirmHeldBefore(data, 2);
// Trạng thái hợp lệ: held=2, sold=2, available=6.

// Bất kỳ caller nào vẫn có thể bỏ qua các hàm kiểm tra:
data.held = 9;
// held + sold = 11 > capacity = 10.
```

Trong ví dụ, ta cố tình cho các field công khai để phơi bày vấn đề. Nếu một hệ thống thật chỉ dùng những field ấy để **deserialize một record**, còn mọi luồng nghiệp vụ đã có ranh giới riêng được kiểm chứng, chưa đủ cơ sở để khẳng định phải thay kiến trúc. Cần đánh giá object đang được sử dụng với **vai trò nào** và **đường nào thật sự sở hữu quyết định**.

## 4. Sau refactoring: trạng thái riêng, API theo hành động

Ta chuyển các thao tác giữ, xác nhận, giải phóng và đóng kho **vào cùng đối tượng sở hữu số ghế**. Thay vì công khai `setHeld` hay `setSold`, object chỉ chấp nhận một ý định có nghĩa nghiệp vụ và tự quyết định nó có hợp lệ không.

Phiên bản dưới dùng **private field `#` của JavaScript**, không chỉ là từ khóa `private` được TypeScript kiểm tra khi biên dịch. Kiểu `InventoryStatus`, `InventorySnapshot` và các helper `requirePositiveSeats`, `requireOpen` là những khai báo ở phần trước.

```ts
class SeatInventory {
  #capacity: number;
  #held = 0;
  #sold = 0;
  #status: InventoryStatus = "open";

  constructor(capacity: number) {
    requirePositiveSeats(capacity);
    this.#capacity = capacity;
  }

  get availableSeats(): number {
    return this.#capacity - this.#held - this.#sold;
  }

  holdSeats(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.availableSeats) {
      throw new Error("NOT_ENOUGH_SEATS");
    }

    // Cập nhật sau khi các điều kiện đã được kiểm tra.
    this.#held += seats;
  }

  confirmHeld(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.#held) {
      throw new Error("NOT_ENOUGH_HELD_SEATS");
    }

    // Một thao tác nghiệp vụ cập nhật hai trường liên quan.
    this.#held -= seats;
    this.#sold += seats;
  }

  releaseHeld(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.#held) {
      throw new Error("NOT_ENOUGH_HELD_SEATS");
    }
    this.#held -= seats;
  }

  close(): void {
    this.requireOpen();
    if (this.#held !== 0) {
      throw new Error("UNRESOLVED_HOLDS");
    }
    this.#status = "closed";
  }

  snapshot(): InventorySnapshot {
    return {
      capacity: this.#capacity,
      held: this.#held,
      sold: this.#sold,
      available: this.availableSeats,
      status: this.#status,
    };
  }

  private requireOpen(): void {
    requireOpen(this.#status);
  }
}
```

Sử dụng theo quy trình:

```ts
const inventory = new SeatInventory(10);
inventory.holdSeats(4);
inventory.confirmHeld(2);
inventory.releaseHeld(2);
inventory.close();

console.log(inventory.snapshot());
// {
//   capacity: 10,
//   held: 0,
//   sold: 2,
//   available: 8,
//   status: "closed"
// }

// inventory.confirmHeld(1); // Ném INVENTORY_CLOSED
// inventory.held = 5;        // Không có public property này.
```

Điểm thay đổi không phải **số method** hay **số dòng code**. Quyết định “giữ thêm ghế có hợp lệ không” giờ thuộc về `SeatInventory.holdSeats`; quyết định chuyển từ giữ sang bán thuộc về `confirmHeld`. Caller không còn tự thực hiện `held -= seats` rồi `sold += seats` ở các vị trí khác nhau.

### Vì sao `confirmHeld` cần một hành động thống nhất?

Xét việc xác nhận 2 trong 4 ghế đang giữ. Đây là **một ý định nghiệp vụ duy nhất** với hậu điều kiện:

```text
Trước: capacity=10, held=4, sold=0, available=6
Hành động: confirmHeld(2)
Sau:   capacity=10, held=2, sold=2, available=6
```

Nếu có hai setter `setHeld(2)` và `setSold(2)`, caller có thể chỉ gọi một trong hai hoặc gọi với giá trị không khớp; giữa hai lệnh còn có thể xuất hiện một snapshot tạm thời phản ánh sai logic. Trong cách thiết kế mới, một lời gọi mang nghĩa **chuyển 2 ghế từ held sang sold**, và object cập nhật các trường liên quan.

Trong một instance JavaScript đồng bộ, thân `confirmHeld` không có `await` hay lời gọi có thể thực thi mã bên ngoài giữa hai phép gán. Vì thế với những đầu vào hợp lệ và bất biến ban đầu đúng, thao tác kết thúc ở trạng thái hợp lệ. Đây là lập luận **trong bộ nhớ**, không phải bảo đảm transaction khi hai tiến trình cùng cập nhật database.

### Đọc các đường bảo vệ bất biến

| Đường vào | Điều được kiểm tra | Trạng thái khi thành công |
| --- | --- | --- |
| `new SeatInventory(capacity)` | Sức chứa là số nguyên an toàn và dương | `held=0`, `sold=0`, `open` |
| `holdSeats(n)` | Kho mở, `n` nguyên dương, `n <= available` | Tăng held, không vượt capacity |
| `confirmHeld(n)` | Kho mở, `n` nguyên dương, `n <= held` | Giảm held, tăng sold cùng số lượng |
| `releaseHeld(n)` | Kho mở, `n` nguyên dương, `n <= held` | Giảm held |
| `close()` | Kho mở, không còn hold | Trạng thái `closed` và số ghế giữ bằng 0 |
| `snapshot()` | Chỉ đọc | Trả một bản sao giá trị, không lộ khả năng ghi |

Khi được tạo đúng cách, `held + sold <= capacity <= Number.MAX_SAFE_INTEGER`. Vì vậy phép cộng thêm trong `holdSeats` và chuyển giữa held/sold trong `confirmHeld` không làm vượt miền số nguyên an toàn; `n` đã được giới hạn bởi available hoặc held. Đây là một ví dụ tại sao **bất biến được thiết kế đầy đủ** giúp ta lập luận về tính an toàn của các phép toán.

## 5. Getter, setter và snapshot: điều gì thực sự được bảo vệ?

**Chuyển public field thành `private` nhưng rồi sinh getter/setter tự do chưa chắc là đóng gói tốt.**

```ts
class WeakInventory {
  private held = 0;
  private sold = 0;

  setHeld(held: number): void {
    this.held = held;
  }

  setSold(sold: number): void {
    this.sold = sold;
  }
}

const weak = new WeakInventory();
weak.setHeld(-100); // Vẫn phá bất biến.
```

Ngay cả khi mỗi setter kiểm tra giá trị không âm, chúng vẫn có thể làm tổng held + sold vượt capacity vì **invariant phụ thuộc nhiều trường**. Nếu chuyển hết trách nhiệm kiểm tra sang service gọi setter, lại quay về vấn đề Data Class ban đầu.

Một getter thì khác: **đọc không nhất thiết phá invariant**, nhưng phải cẩn thận khi trả về object hoặc collection có thể bị sửa:

```ts
type SeatHold = { reservationId: string; seats: number };

class LeakyHolds {
  private holds: SeatHold[] = [
    { reservationId: "r-1", seats: 2 },
  ];

  getHolds(): ReadonlyArray<SeatHold> {
    return this.holds;
  }
}

const holds = new LeakyHolds();
const view = holds.getHolds();
// Ép kiểu hoặc mã JavaScript khác vẫn có thể sửa phần tử:
(view[0] as SeatHold).seats = -20;
```

`ReadonlyArray` chỉ giúp ngăn một số lệnh ở lúc kiểm tra kiểu TypeScript; nó không bảo vệ runtime hoặc **object con còn mutable**. Một phương án an toàn khi cần trả collection là tạo snapshot mới, sao chép đủ sâu theo cấu trúc dữ liệu, hoặc cung cấp API chỉ đọc không làm lộ tham chiếu nội bộ. Tránh copy sâu máy móc nếu đối tượng rất lớn hoặc có dữ liệu cần giữ identity; hãy chọn ranh giới phù hợp.

Trong `SeatInventory`, `snapshot()` trả một object mới chỉ gồm `number` và chuỗi trạng thái. Caller có thể sửa bản sao bằng JavaScript nếu ép kiểu, nhưng không chạm đến private fields. Nếu yêu cầu cả snapshot bản thân cũng bất biến ở runtime, có thể đóng băng snapshot, song đó là **hợp đồng bổ sung** chứ không cần thiết để bảo vệ trạng thái nội bộ trong ví dụ.

## 6. So sánh trước và sau theo trách nhiệm và sự phụ thuộc

| Góc nhìn | Trước: `SeatInventoryBefore` | Sau: `SeatInventory` |
| --- | --- | --- |
| Sở hữu dữ liệu | Có field công khai | Giữ field nội bộ `#` |
| Sở hữu quy tắc | Các hàm `holdSeatsBefore`, `confirmHeldBefore` ở ngoài | Các method của chính object |
| Caller có thể bỏ validation? | Có: sửa trực tiếp field | Không qua public API đã định nghĩa |
| Một thao tác cập nhật hai trường | Caller/hàm ngoài phải tự điều phối | `confirmHeld` thực hiện một hành động |
| Hình thức đọc dữ liệu | Truy cập trực tiếp hoặc helper | Snapshot chỉ đọc theo ngữ nghĩa |
| Nơi thay chính sách | Cần khảo sát nhiều hàm và đường ghi | Ranh giới chính nằm ở `SeatInventory` |
| Chi phí | Đơn giản cho transport và script nhỏ | Thêm hành vi/domain type, cần quản lý vòng đời |

Sơ đồ phụ thuộc hợp lý sau khi tách trách nhiệm:

```mermaid
flowchart TD
  A["HTTP / CLI / message handler"] --> B["Application service"]
  B --> C["SeatInventory: domain invariants"]
  B --> D["Repository: load/save + concurrency"]
  E["External data: JSON/DB"] --> F["Parser / mapper"]
  F --> B
  C --> G["InventorySnapshot: read-only view"]
```

Luồng handler và application service có thể xác thực người dùng, chọn sự kiện, nạp inventory, gọi `holdSeats`, lưu thay đổi rồi trả kết quả. Domain object không cần biết HTTP, SQL hay mã lỗi nhà cung cấp. Đây là cách giảm *Feature Envy* mà không biến domain object thành một “God Object” làm tất cả việc.

## 7. Characterization test: bảo vệ hành vi và phát hiện đường ghi sai

Với hệ thống đã chạy, nên viết **characterization tests** ghi nhận hành vi hiện có qua các đường hợp lệ trước khi thay đổi cấu trúc. Sau đó dùng cùng các kịch bản để đối chiếu phiên bản mới. Test phải xác minh **trạng thái sau thao tác**, không chỉ việc phương thức có ném lỗi hay không.

Đoạn dưới dùng Vitest. Giả định các lớp, kiểu và hàm ở các phần trước đã được khai báo trong cùng module test hoặc import phù hợp. Ta tạo một adapter cho đường cũ để test có cùng giao diện, còn phiên bản mới tự cung cấp những hành động đó:

```ts
import { describe, expect, it } from "vitest";

type InventoryActions = {
  holdSeats(seats: number): void;
  confirmHeld(seats: number): void;
  releaseHeld(seats: number): void;
  close(): void;
  snapshot(): InventorySnapshot;
};

function beforeAdapter(capacity: number): InventoryActions {
  const data = new SeatInventoryBefore(capacity);
  return {
    holdSeats: (seats) => holdSeatsBefore(data, seats),
    confirmHeld: (seats) => confirmHeldBefore(data, seats),
    releaseHeld: (seats) => releaseHeldBefore(data, seats),
    close: () => closeInventoryBefore(data),
    snapshot: () => snapshotBefore(data),
  };
}

const variants: Array<{
  name: string;
  create: (capacity: number) => InventoryActions;
}> = [
  { name: "trước: thao tác qua hàm bên ngoài", create: beforeAdapter },
  { name: "sau: thao tác thuộc đối tượng", create: (n) => new SeatInventory(n) },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("khởi tạo đúng trạng thái và số ghế trống", () => {
      const inventory = variant.create(10);
      expect(inventory.snapshot()).toEqual({
        capacity: 10,
        held: 0,
        sold: 0,
        available: 10,
        status: "open",
      });
    });

    it("giữ, xác nhận, giải phóng không đổi tổng ghế", () => {
      const inventory = variant.create(10);
      inventory.holdSeats(4);
      inventory.confirmHeld(2);
      inventory.releaseHeld(1);

      expect(inventory.snapshot()).toEqual({
        capacity: 10,
        held: 1,
        sold: 2,
        available: 7,
        status: "open",
      });
    });

    it("không giữ vượt số ghế còn lại", () => {
      const inventory = variant.create(5);
      inventory.holdSeats(4);
      const before = inventory.snapshot();

      expect(() => inventory.holdSeats(2))
        .toThrow("NOT_ENOUGH_SEATS");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("không xác nhận hoặc giải phóng quá số ghế đang giữ", () => {
      const inventory = variant.create(5);
      inventory.holdSeats(1);
      const before = inventory.snapshot();

      expect(() => inventory.confirmHeld(2))
        .toThrow("NOT_ENOUGH_HELD_SEATS");
      expect(() => inventory.releaseHeld(2))
        .toThrow("NOT_ENOUGH_HELD_SEATS");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("từ chối giá trị không nguyên hoặc không dương", () => {
      const inventory = variant.create(5);
      const before = inventory.snapshot();

      expect(() => inventory.holdSeats(0))
        .toThrow("INVALID_SEAT_COUNT");
      expect(() => inventory.holdSeats(1.5))
        .toThrow("INVALID_SEAT_COUNT");
      expect(() => inventory.holdSeats(Number.NaN))
        .toThrow("INVALID_SEAT_COUNT");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("chỉ đóng kho khi không còn ghế giữ", () => {
      const inventory = variant.create(4);
      inventory.holdSeats(2);
      const before = inventory.snapshot();

      expect(() => inventory.close()).toThrow("UNRESOLVED_HOLDS");
      expect(inventory.snapshot()).toEqual(before);

      inventory.releaseHeld(2);
      inventory.close();
      expect(inventory.snapshot().status).toBe("closed");
      expect(() => inventory.holdSeats(1)).toThrow("INVENTORY_CLOSED");
      expect(() => inventory.close()).toThrow("INVENTORY_CLOSED");
    });

    it("sức chứa khởi tạo phải là số nguyên dương", () => {
      expect(() => variant.create(0)).toThrow("INVALID_SEAT_COUNT");
      expect(() => variant.create(-1)).toThrow("INVALID_SEAT_COUNT");
      expect(() => variant.create(2.5)).toThrow("INVALID_SEAT_COUNT");
    });
  });
}
```

Các test trên **có cùng kết quả** ở cả hai phiên bản vì chúng chỉ dùng những hàm/hành động đã được định nghĩa hợp lệ. Chúng ghi lại số ghế, ngoại lệ và yêu cầu “thao tác thất bại không làm thay đổi trạng thái”.

Nhưng chính thiết kế trước refactoring còn có **một đường ghi bổ sung không được kiểm soát**. Có thể kiểm chứng riêng:

```ts
it("phiên bản cũ cho phép caller tạo trạng thái sai", () => {
  const old = new SeatInventoryBefore(10);
  old.held = 11;
  expect(old.held + old.sold).toBeGreaterThan(old.capacity);
});

it("thay snapshot của phiên bản mới không sửa được đối tượng", () => {
  const current = new SeatInventory(10);
  const copy = current.snapshot();
  (copy as { held: number }).held = 11;

  expect(current.snapshot().held).toBe(0);
  expect(current.availableSeats).toBe(10);
});
```

Chỗ này giúp phân biệt hai mục tiêu: **bảo toàn hành vi hợp lệ** và **chặn trạng thái bất hợp lệ vốn có thể tạo ra bằng đường ghi công khai**. Mục tiêu thứ hai là một **siết chặt hợp đồng có chủ ý**; nếu code bên ngoài đang dựa vào khả năng chỉnh trực tiếp các field để sửa dữ liệu, refactoring sẽ tác động đến caller ấy. Không nên gọi mọi thay đổi về mức truy cập dữ liệu là “tương đương hoàn toàn” mà chưa rà soát thực tế.

Với hệ thống thật, cần thêm test cho lưu/khôi phục dữ liệu, serialize/deserialize, xử lý nhiều request và tác động của quyền truy cập. Test minh họa này không chứng minh toàn bộ trường hợp runtime đều tương đương và không thực hiện bất cứ I/O nào.

## 8. Phân biệt domain object với DTO, record và ORM model

Một lớp **có ít hành vi không đồng nghĩa với mùi mã**. Trước khi chuyển logic vào object, hãy phân biệt vai trò:

| Vai trò | Ví dụ | Điều quan trọng nhất |
| --- | --- | --- |
| **Domain object / aggregate** | `SeatInventory` quyết định giữ, bán, đóng kho | Bảo vệ bất biến và vòng đời được phép |
| **DTO / API response** | `InventorySnapshot` mang dữ liệu ra ngoài | Định dạng hợp đồng, khả năng serialize, không tự sở hữu quy tắc chuyển trạng thái |
| **Persistence record** | Cột `capacity`, `held`, `sold`, `status` từ DB | Ánh xạ đúng dữ liệu và toàn vẹn lưu trữ |
| **Read model / projection** | Thống kê số ghế của nhiều sự kiện | Truy vấn, hiển thị, báo cáo; có thể chỉ đọc |
| **Input command** | `{ eventId, seats }` nhận từ HTTP | Parse hình dạng dữ liệu, quyền người gọi, chuyển thành hành động hợp lệ |

Một DTO như sau hoàn toàn có thể đúng nhiệm vụ:

```ts
type SeatInventoryResponse = {
  eventId: string;
  capacity: number;
  held: number;
  sold: number;
  available: number;
  status: InventoryStatus;
};
```

Không cần tạo `SeatInventoryResponseManager` chỉ để thêm getter/setter vào các field trả về JSON. Nhưng **đừng dùng DTO mutable làm nguồn trạng thái domain**, rồi yêu cầu mọi service tự nhớ các bất biến. Ranh giới có thể là: parse input → nạp hoặc tạo entity hợp lệ → gọi hành động → lưu → chuyển snapshot thành DTO.

### TypeScript type không thay validation runtime

Kiểu `number` có thể nhận `NaN`, `Infinity`, số âm hoặc số thập phân; union `InventoryStatus` có thể bị vượt qua khi nhận JSON không tin cậy hoặc ép kiểu. Các hàm như `requirePositiveSeats` bảo vệ **giá trị đến từ input**; parser API vẫn cần xác thực shape và xử lý lỗi thích hợp.

Nếu dùng hệ thống ORM để tái tạo object, không nên cho ORM gán tự do các field private và bỏ qua kiểm tra. Cần một cơ chế **rehydrate có kiểm chứng** hoặc ánh xạ qua factory được thiết kế để nạp lại trạng thái đã lưu. Constructor khởi tạo kho mới của ví dụ luôn đặt held/sold bằng 0, do đó **không thể** dùng nó nguyên trạng để khôi phục một kho đã bán ghế mà vẫn giữ đúng dữ liệu lịch sử. Cách khôi phục phải kiểm tra `held + sold <= capacity` và trạng thái `closed` theo hợp đồng, đồng thời xử lý rõ trường hợp dữ liệu cũ không hợp lệ.

## 9. Bất biến trong object không thay thế giao dịch và phân quyền

**Bảo vệ trạng thái trong bộ nhớ** và **bảo vệ trạng thái trên toàn hệ thống** là hai yêu cầu liên quan nhưng khác nhau.

### Hai request đồng thời vẫn có thể bán quá số ghế

Giả sử database có bản ghi `capacity=10, held=0, sold=8`. Hai request A và B cùng nạp bản ghi đó thành hai instance khác nhau:

```text
Thời điểm       Request A                     Request B
T0             Đọc sold=8, available=2       Đọc sold=8, available=2
T1             holdSeats(2) -> held=2        holdSeats(2) -> held=2
T2             Lưu bản ghi từ A              Lưu bản ghi từ B
Kết quả        Mỗi object đều tự hợp lệ, nhưng yêu cầu có thể bị ghi đè
```

Hai object không có dữ liệu chung trong bộ nhớ. Chỉ dùng `private` và validation trong entity **không thể ngăn lost update**. Nếu cả hai request đã báo giữ ghế thành công, một bản ghi cuối cùng có thể chỉ phản ánh một lần giữ: hệ thống đã hứa nhiều hơn những gì còn được lưu.

Có thể cân nhắc optimistic locking với `version`, transaction và điều kiện cập nhật, row lock, hoặc thao tác nguyên tử do database hỗ trợ. Cách cụ thể phụ thuộc hệ lưu trữ và nghiệp vụ đặt vé. Không tự chọn một cơ chế concurrency chỉ vì lớp đã được tách; cần kiểm thử tình huống nhiều yêu cầu thực sự.

### Quyền thao tác cũng nằm ngoài invariant nội bộ

`SeatInventory.holdSeats(2)` có thể xác định còn ghế và kho đang mở, nhưng **không biết** người đang gửi request có quyền giữ ghế sự kiện đó không. Application service thường cần xác thực, kiểm tra giới hạn theo khách hàng, tra cứu giá vé, kiểm soát idempotency và lưu một transaction trước khi xác nhận với người dùng.

Một luồng có thể như sau:

```text
HTTP request { eventId, seats }
       │
       ▼
Input boundary
  - Kiểm tra seats đúng kiểu và định dạng
  - Xác thực người dùng / quyền truy cập
       │
       ▼
Application service
  - Nạp SeatInventory và version
  - Gọi inventory.holdSeats(seats)
  - Lưu có kiểm tra version / transaction
       │
       ▼
Trả kết quả sau khi lưu thành công
```

Trong ví dụ, domain entity có nhiệm vụ bảo vệ ghế và vòng đời của kho, **không trực tiếp gửi email, truy vấn SQL hoặc thực hiện thanh toán**. Dồn tất cả I/O vào entity có thể chuyển mùi mã từ Data Class sang Large Class hoặc khiến test bất biến phải phụ thuộc hạ tầng.

### Đưa quy tắc vào object không có nghĩa kiểm tra chỉ tồn tại ở một tầng

Input validator và database constraint có thể kiểm tra một số điều kiện **cùng hình thức** nhưng với mục đích khác nhau: lớp input bảo vệ biên dữ liệu không tin cậy, domain object bảo vệ chuyển trạng thái, database hỗ trợ toàn vẹn khi có nhiều đường ghi hoặc nhiều request. Việc có kiểm tra ở nhiều tầng không tự động là *Duplicate Code* xấu; cần phân biệt **lặp tri thức nghiệp vụ không có owner** với **phòng vệ tại các ranh giới độc lập**.

## 10. Những sai lầm khi sửa Data Class

### 10.1. Thay public field bằng hàng loạt setter

`setHeld` và `setSold` không mô tả nghiệp vụ “xác nhận giữ ghế” và dễ làm mất sự nhất quán liên trường. Hãy chọn method diễn đạt ý định như `confirmHeld`, có tiền và hậu điều kiện rõ.

### 10.2. Dời tất cả logic vào object và tạo God Object

Nếu đưa vào `SeatInventory` cả thanh toán, gửi SMS, chọn vị trí trên sơ đồ, báo cáo doanh thu, quyền quản trị và công thức giá vé, đối tượng sẽ có quá nhiều lý do thay đổi. Đóng gói đúng là **đặt bất biến ở nơi sở hữu dữ liệu**, không phải gom toàn bộ use case về một lớp.

### 10.3. Phơi bày collection mutable qua getter

`ReadonlyArray<T>` hoặc `Readonly<T>` là công cụ hữu ích khi biên dịch nhưng không tự khóa các reference ở runtime. Nếu caller có thể sửa object lồng nhau, invariant có thể bị phá. Cân nhắc snapshot, sao chép có chủ đích, cấu trúc bất biến, hoặc API chỉ trả những giá trị cần thiết.

### 10.4. Chuyển trách nhiệm nhưng giữ hai nguồn sự thật

Nếu `SeatInventory` có `#sold` còn application service cũng giữ `cachedSold` và tự cập nhật, hai giá trị có thể lệch. Cần xác định nguồn sự thật, điểm cache được cập nhật và giới hạn nhất quán. Nếu thật sự dùng read model hoặc cache, nó phải được coi là **bản sao có vòng đời riêng**, không phải một nơi tùy ý ghi trạng thái domain.

### 10.5. Thay đổi ngầm hành vi cũ trong refactoring

Giả sử mã cũ **cho phép** đóng kho khi còn ghế đang giữ và tự hủy mọi hold. Thiết kế mới của ví dụ ném `UNRESOLVED_HOLDS` thay vì hủy. Đây là **thay đổi nghiệp vụ**, không thể nói hai phiên bản tương đương. Trước khi sửa, phải xác nhận yêu cầu, ghi characterization tests cho hành vi cũ và chốt chính sách mới với người sở hữu nghiệp vụ.

Tương tự, nếu mã cũ cho phép giữ số ghế bằng 0 như thao tác no-op, việc chuyển sang ném `INVALID_SEAT_COUNT` cần được xem là thay đổi hợp đồng đối với những caller đó. Đừng viết test chỉ cho hành vi mới rồi giả định mọi người dùng cũ đều không bị ảnh hưởng.

### 10.6. Lộ cách lưu nội bộ qua public API

`setStatus("closed")` khiến caller hiểu cột dữ liệu hơn là thao tác nghiệp vụ; khi thêm trạng thái `paused`, nhiều nơi phải điều chỉnh. `close()` giúp tập trung ý nghĩa của chuyển trạng thái. Tuy vậy, một hệ thống cần API quản trị để khôi phục sự kiện bị đóng nhầm có thể cần hành động bổ sung; thiết kế nên mô tả chính xác use case đó chứ không mở lại setter vô điều kiện.

### 10.7. Tự coi object bất biến là đủ để chống concurrency

Value object và private state giúp giữ tính hợp lệ của từng instance; hai instance ở hai server vẫn có thể ghi đè nhau. Cần transaction, versioning hoặc cơ chế nhất quán phù hợp. Tránh nhầm *atomicity của một lời gọi đồng bộ trong một instance* với *atomicity của nhiều thay đổi qua mạng/database*.

### 10.8. Bắt DTO phải có đầy đủ phương thức nghiệp vụ

DTO phục vụ serialization có thể công khai dữ liệu và không có method nào. Biến mọi response thành một entity phức tạp sẽ làm API khó sử dụng và phụ thuộc domain không cần thiết. Đánh giá theo **vai trò của cấu trúc**, không chỉ bằng việc nó thiếu hành vi.

## 11. Quy trình refactoring theo bằng chứng

Một quy trình kiểm chứng từ Data Class sang domain object có thể gồm:

1. **Xác nhận mục đích của lớp.** Nó là DTO, persistence record, projection hay object thực sự đại diện cho trạng thái nghiệp vụ? Đừng làm giàu hành vi cho lớp vận chuyển dữ liệu chỉ vì tên “Data Class”.
2. **Ghi invariant và trạng thái hợp lệ.** Liệt kê điều kiện mỗi trường, điều kiện liên trường, chuyển trạng thái và hậu điều kiện khi một thao tác thất bại. Hỏi người sở hữu nghiệp vụ những chỗ chưa rõ.
3. **Tìm mọi đường ghi.** Xem setter, constructor, ORM, code sinh, script, controller, job, mapping từ JSON và các caller có thể sửa collection. Static search là một manh mối, không bao phủ mọi đường gọi động.
4. **Ghi hành vi hiện hành bằng test.** Chọn ca bình thường, biên, lỗi, state transition, serialization và hành vi của các caller dùng public field. Đánh dấu những lối ghi sai cần chặn như một thay đổi có chủ ý.
5. **Thiết kế API theo ý định.** Chọn hành động như `holdSeats` hoặc `confirmHeld` thay cho cập nhật field. Chuyển các quy tắc cần dữ liệu nội bộ về owner, và giữ chính sách nhiều đối tượng tại service thích hợp.
6. **Thay đổi từng luồng gọi.** Có thể tạo façade/adapter tạm thời để chuyển tiếp các caller cũ trong phạm vi được kiểm soát. Tránh để API bypass validation tồn tại vô thời hạn.
7. **Thu hẹp khả năng ghi.** Đổi field thành private, không trả mutable reference và không để framework tái tạo object bằng cách bỏ qua invariant. Xem xét snapshot/read model cho các bên chỉ cần đọc.
8. **Đảm bảo lưu trữ và đồng thời.** Thiết kế mapper/rehydration cho dữ liệu đã lưu, kiểm tra optimistic locking hoặc transaction khi cần; giữ đúng quyền và hợp đồng API.
9. **Đối chiếu kết quả và phạm vi thay đổi.** Kiểm tra test trước/sau, nơi phải sửa khi quy tắc đổi, số điều kiện bị lặp, mức dễ hiểu và rủi ro truy cập sai. Nếu object mới có nhiều trách nhiệm hơn mức cần thiết, xem lại ranh giới.

Không cần thực hiện mọi bước với cùng mức chi phí cho một lớp nhỏ trong ứng dụng đơn giản; nhưng nếu dữ liệu liên quan tiền, chỗ ngồi, quota hoặc các quyền quan trọng, việc chứng minh invariant và đường ghi có giá trị lớn hơn công thức đếm số getter/setter.

### Đánh giá bằng chỉ số mà không áp đặt ngưỡng

| Chỉ số / dấu hiệu | Có thể gợi ý | Điều không thể kết luận chỉ từ nó |
| --- | --- | --- |
| Nhiều getter/setter, ít method nghiệp vụ | Có thể chỉ đang mang dữ liệu | DTO cũng có thể có hình dạng đó và hoàn toàn đúng |
| Nhiều nơi sửa cùng một field | Dữ liệu thiếu owner hoặc có nhiều use case | Mọi nơi sửa đều sai hoặc cần gom vào cùng một class |
| Điều kiện `held + sold <= capacity` lặp lại | Có thể nhân bản invariant nghiệp vụ | Kiểm tra ở DB và domain luôn là trùng mã không cần thiết |
| Lịch sử lỗi do số ghế âm/vượt capacity | Bằng chứng cần bảo vệ trạng thái | Private field tự sửa được concurrency hoặc dữ liệu lịch sử |
| Khi thêm quy tắc phải sửa nhiều caller | Nguy cơ Shotgun Surgery | Tách một class chắc chắn là cách sửa tối ưu |
| Test invariant có thể chạy không cần DB | Một ranh giới domain có thể đã rõ hơn | Không cần integration/concurrency tests |

Các số đo như số dòng, LCOM, số field public và test coverage có thể giúp ưu tiên khu vực cần đọc. Chúng không thay thế được câu hỏi về **trách nhiệm thật**, nghiệp vụ và hành vi đang được sử dụng.

## 12. Bài tập đọc mã và thảo luận

### Tình huống A — một setter “đã có validation”

Một lớp giữ ba field `capacity`, `held` và `sold`, với setter riêng cho mỗi field. Mỗi setter kiểm tra giá trị là số nguyên không âm. Một caller lần lượt gọi:

```ts
// Sức chứa đã có: 10, held=6, sold=2.
// Caller muốn chuyển 4 ghế giữ sang đã bán.
data.setHeld(2);
data.setSold(6);
```

**Hỏi:** Vì sao việc mỗi setter tự kiểm tra giá trị không âm vẫn chưa đủ? Nếu một lời gọi thất bại giữa chừng thì hậu quả gì?

Gợi ý: bất biến liên trường là `held + sold <= capacity` và ý định thật sự là **xác nhận 4 ghế**. Hai setter chỉ biết các giá trị mới riêng rẽ, không chứng minh chúng là một chuyển đổi hợp lệ hay được cam kết cùng nhau. Một hành động `confirmHeld(4)` có thể kiểm tra số ghế đang giữ và cập nhật trọn vẹn trong object. Nếu cần lưu qua database, còn phải xử lý transaction.

### Tình huống B — một DTO chỉ chứa dữ liệu

Nhóm frontend nhận response:

```ts
type InventoryCardDto = {
  eventTitle: string;
  availableSeats: number;
  soldSeats: number;
};
```

**Hỏi:** Có cần chuyển DTO này thành lớp `InventoryCard` với `holdSeats` và `confirmHeld` không?

Gợi ý: không. Đây là một **read projection** phục vụ hiển thị, không phải chủ thể quyết định chuyển trạng thái ghế. Hành động nghiệp vụ phải đi qua use case và entity thực, không được tính trực tiếp dựa trên dữ liệu UI có thể đã cũ.

### Tình huống C — phương thức ở service đọc nhiều field

Một application service có code:

```ts
function canHoldMore(data: SeatInventoryBefore, seats: number): boolean {
  return (
    data.status === "open" &&
    seats > 0 &&
    data.held + data.sold + seats <= data.capacity
  );
}
```

**Hỏi:** Đoạn này có phải bằng chứng chắc chắn của Feature Envy và nên Move Method ngay không?

Gợi ý: nó là **tín hiệu** logic đang hiểu dữ liệu nội bộ, nhưng chưa đủ kết luận. Phải xem trách nhiệm thật, các nơi sử dụng và các lỗi. Có thể đưa chính sách kiểm tra availability vào `SeatInventory` để tránh bypass. Tuy vậy, nếu service còn kiểm tra quota người dùng hoặc quyền mua, phần đó không nên đẩy hết vào inventory. Lưu ý phép cộng `held + sold + seats` cũng cần được xem xét với miền số nguyên an toàn; dùng available đã được bảo vệ thường dễ lập luận hơn.

### Tình huống D — khôi phục dữ liệu lịch sử

Một record từ database có `capacity=10`, `held=4`, `sold=8`. Hệ thống mới có factory xác minh `held + sold <= capacity` và từ chối record đó.

**Hỏi:** Nên tự đặt `held=2` để tránh lỗi và tiếp tục chạy không?

Gợi ý: không tự ý sửa số ghế đang giữ. Cần xác minh nguyên nhân, dữ liệu đơn hàng và hợp đồng đã cam kết. Quyết định cách sửa lịch sử, quarantine, cảnh báo hoặc quy trình nghiệp vụ khác thuộc trách nhiệm có chủ sở hữu và cần test; factory từ chối dữ liệu sai giúp phát hiện vấn đề, nhưng không thay thế kế hoạch migration.

### Tình huống E — hai khách hàng giữ ghế cùng lúc

Hai request cùng đọc `availableSeats=1` từ hai bản sao inventory rồi đều gọi `holdSeats(1)` thành công. **Hỏi:** Nếu object đã bảo vệ invariant, vì sao vẫn có nguy cơ hứa giữ cùng một chỗ cho hai khách hàng?

Gợi ý: invariant mỗi instance chỉ đúng cho dữ liệu trong bộ nhớ của request đó. Cần kiểm soát cập nhật đồng thời tại repository/DB, chẳng hạn version check hoặc transaction thích hợp, và chỉ trả kết quả thành công khi việc lưu được cam kết.

### Tình huống F — yêu cầu hết hạn giữ ghế

Sản phẩm thêm “một lượt giữ ghế tự hết hạn sau 10 phút” và muốn hệ thống có thể giải phóng ghế qua job.

**Hỏi:** Có nên thêm ngay `held = 0` trực tiếp từ cron job không? Cần thay đổi mô hình ở đâu?

Gợi ý: một tổng `held` không đủ để biết **lượt giữ nào** hết hạn, đã được xác nhận hay chưa. Cần mô hình hóa reservation/hold có ID, thời gian và vòng đời thích hợp, quyết định ranh giới sở hữu và xử lý concurrency/idempotency. Không mở setter chỉ để phục vụ job. Đây là một **thay đổi nghiệp vụ mới**, không phải lỗi thiếu một phương thức giải phóng của code minh họa.

### Tình huống G — mở lại kho đã đóng

Một quản trị viên muốn mở lại kho ghế đã đóng nhầm. **Hỏi:** Có nên bổ sung `setStatus("open")`?

Gợi ý: trước tiên xác minh ai được phép mở lại, điều kiện trạng thái, ảnh hưởng đến vé đã bán và audit. Có thể tạo hành động `reopen` với tiền/hậu điều kiện rõ, kiểm tra quyền ở application service và ghi sự kiện thích hợp. Setter tự do không diễn đạt được chính sách đó.

## 13. Checklist review: trạng thái có thật sự được đóng gói?

### Mô hình và bất biến

- Object có thực sự **sở hữu trạng thái nghiệp vụ**, hay chỉ là DTO/record phục vụ truyền dữ liệu?
- Đã mô tả được các điều kiện luôn đúng, nhất là **bất biến liên trường**?
- Constructor/factory có tạo trạng thái hợp lệ không? Mọi đường rehydrate dữ liệu cũ có được xem xét chưa?
- Các trạng thái và chuyển trạng thái hợp lệ có tên rõ, ví dụ `close` thay cho `setStatus` không?

### Đường ghi và an toàn cập nhật

- Mọi lời gọi public có thể thay đổi dữ liệu có đi qua kiểm tra cần thiết không?
- Có setter, collection mutable hoặc object lồng nhau bị lộ ra khiến caller sửa lách validation không?
- Các thao tác đổi nhiều field có giữ nguyên trạng thái cũ nếu kiểm tra thất bại không?
- Những use case đặc biệt (admin, migration, cron, hoàn tiền, hết hạn) đã có **hành động có nghĩa** thay vì sửa trực tiếp field chưa?

### Trách nhiệm và vận hành

- Invariant nội bộ có nằm ở domain object, trong khi authorization, I/O và orchestration vẫn ở ranh giới phù hợp không?
- Có test cho ca hợp lệ, ca bị từ chối, giới hạn giá trị, trạng thái sau lỗi và snapshot không?
- Dữ liệu lịch sử, transaction, cập nhật đồng thời và khả năng khôi phục đã được xử lý khi cần chưa?
- Đã kiểm chứng những caller đang dùng public field trước khi thu hẹp API chưa?
- Sau refactoring, quy tắc có **ít nơi sở hữu hơn**, khả năng bảo trì cao hơn mà không tạo God Object hoặc tầng abstraction không cần thiết không?

**Kết luận:** Đóng gói trạng thái không phải là đổi tất cả field sang `private` rồi sinh getter/setter. Mục tiêu là **làm cho hành động nghiệp vụ trở thành con đường hợp lệ duy nhất để thay đổi trạng thái domain**, sao cho bất biến được bảo vệ và kiểm thử tại nơi có trách nhiệm. Hãy giữ DTO đơn giản khi nó chỉ truyền dữ liệu, giữ I/O và transaction ở tầng phù hợp, và dùng bằng chứng từ caller, test, lỗi và lịch sử thay đổi để quyết định refactoring thay vì xử lý Data Class một cách máy móc.
