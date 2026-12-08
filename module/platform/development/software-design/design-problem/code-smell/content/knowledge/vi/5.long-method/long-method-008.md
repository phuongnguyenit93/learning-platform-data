# Kiểm chứng thứ tự thực thi, tác dụng phụ và xử lý ngoại lệ sau tách

> **Chương:** Hàm quá dài  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện Long Method và các code smell liên quan, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp.

**Extract Method/Extract Function** là kỹ thuật thường dùng để làm rõ một **Long Method**: đặt tên cho các bước có ý nghĩa và đưa phần chi tiết vào những hàm nhỏ hơn. Nhưng một hàm vẫn có thể cho kết quả cuối giống trước trong trường hợp thành công, đồng thời **đổi thứ tự ghi dữ liệu, gửi thông báo quá sớm hoặc nuốt ngoại lệ** ở trường hợp thất bại. Khi đó, refactoring đã làm đổi hành vi quan sát được dù mã có vẻ gọn hơn.

Bài này tập trung vào việc **kiểm chứng sau khi tách hàm**: thứ tự các bước, tác dụng phụ (side effects), phạm vi `try/catch/finally`, đường đi của ngoại lệ, luồng bất đồng bộ và các trường hợp lỗi từng phần. Các ví dụ TypeScript dùng nghiệp vụ xác nhận đơn hàng **minh họa**, không phải mẫu giao dịch thanh toán hoàn chỉnh.

Sau bài học, bạn có thể:

- Xác định “giữ nguyên hành vi” gồm những gì ngoài giá trị trả về.
- Viết được chuỗi sự kiện kỳ vọng cho cả đường thành công và thất bại.
- Tách một Long Method mà vẫn bảo toàn vị trí `await`, phạm vi bắt lỗi, tác dụng phụ và các lần gọi.
- Xây dựng characterization test với fake dependency để so sánh hành vi trước/sau.
- Phân biệt lỗi do refactoring với lỗi thiết kế hoặc nghiệp vụ đã tồn tại, từ đó quyết định sửa riêng.

## 1. Refactoring phải bảo toàn những hành vi nào?

Refactoring là thay đổi cấu trúc nội bộ nhưng giữ nguyên **hành vi quan sát được theo hợp đồng hiện tại**. Với hàm thuần, thường dễ bắt đầu bằng đầu vào và đầu ra. Với hàm điều phối nhiều hệ thống, cần nhìn thêm **dấu vết tác dụng phụ** và **quy tắc xử lý lỗi**.

| Khía cạnh | Câu hỏi kiểm chứng | Ví dụ |
| --- | --- | --- |
| **Giá trị trả về** | Cùng đầu vào có trả cùng giá trị và cùng kiểu không? | Số tiền, trạng thái, ID giao dịch |
| **Thứ tự thực thi** | Các bước có diễn ra theo cùng thứ tự bắt buộc không? | Phải kiểm tra đơn trước khi giữ tồn kho |
| **Tác dụng phụ** | Ghi/đọc trạng thái, gửi email, phát event, gọi API có xảy ra như trước không? | Không gửi email xác nhận trước khi ghi trạng thái thanh toán |
| **Số lần thực thi** | Từng thao tác xảy ra đúng số lần không? | Không capture tiền hai lần |
| **Ngoại lệ/lỗi** | Lỗi nào được ném/trả về; có bị đổi thành kết quả mặc định không? | Lỗi từ gateway tiếp tục đến caller |
| **Phạm vi bù trừ/dọn dẹp** | Khi lỗi xuất hiện, có rollback, release, log hoặc cleanup như trước không? | Release tồn kho nếu xử lý thanh toán thất bại |
| **Thời điểm và bất đồng bộ** | Hàm có chờ thao tác hoàn tất trước bước kế tiếp không? | `await markPaid()` trước khi gửi biên nhận |
| **Đầu vào và trạng thái** | Có đọc cùng snapshot, mutate cùng đối tượng, giữ cùng vòng đời transaction không? | Giá được chốt ở đúng thời điểm |

Một bản kiểm chứng hữu ích cần quan sát **đường đi** thay vì chỉ kiểm tra kết quả cuối cùng. Ví dụ hai triển khai cùng trả `void` nhưng một triển khai gửi email trước khi database ghi thành công: với test chỉ kiểm tra return, lỗi có thể bị bỏ sót.

### Từ “thứ tự trong code” đến “thứ tự có nghĩa”

Không phải mọi dòng đều cần giữ đúng vị trí. Chuyển một phép tính thuần, không phụ thuộc trạng thái thay đổi, sang hàm riêng thường an toàn. Nhưng nếu việc tính toán **đọc clock, biến toàn cục, cấu hình có thể đổi, database hoặc một object đang bị mutate**, thời điểm tính toán có thể là phần của hành vi. Thứ tự quan trọng phải dựa trên phụ thuộc dữ liệu và hợp đồng, không dựa thuần túy vào thứ tự hiển thị.

## 2. Nhận diện các vùng rủi ro trong Long Method

Trước khi Extract Function, đánh dấu các loại thao tác bên trong hàm:

| Loại thao tác | Ví dụ | Nguy cơ khi di chuyển |
| --- | --- | --- |
| **Kiểm tra điều kiện** | `validateOrder(order)` | Chuyển xuống sau I/O sẽ gây tác dụng phụ cho đơn không hợp lệ |
| **Tính toán thuần** | `calculateSubtotal(lines)` | Đổi giá trị khi truyền nhầm snapshot hoặc thay công thức |
| **Đọc trạng thái ngoài** | `loadRate()`, `Date.now()` | Thời điểm đọc, số lần đọc hoặc tính nhất quán thay đổi |
| **Ghi trạng thái** | `db.update()`, `inventory.reserve()` | Đổi thứ tự commit và nguy cơ cập nhật từng phần |
| **Tương tác ngoài** | Capture payment, gọi API, gửi email | Gọi lặp hoặc gọi quá sớm gây hiệu ứng khó đảo ngược |
| **Ngoại lệ** | `throw`, `catch`, `finally`, retry | Phạm vi bắt lỗi và lỗi lộ ra caller bị thay đổi |
| **Bất đồng bộ** | `await`, `Promise.all`, callback | Thay quan hệ trước–sau hoặc làm việc chạy song song |

Một sơ đồ luồng có chú thích “đọc”, “ghi”, “có thể throw” và “bắt buộc chờ” thường có giá trị hơn việc đếm dòng. Nếu nhiều vùng độc lập có tên rõ, Long Method có thể là ứng viên tốt cho Extract Function; nếu các vùng cùng duy trì một bất biến quan trọng, việc tách phải giữ ranh giới bất biến ấy.

## 3. Ví dụ xuyên suốt: xác nhận đơn hàng trước khi tách

Giả định hệ thống có các bước: kiểm tra yêu cầu, giữ tồn kho, capture thanh toán, ghi nhận đơn đã thanh toán, gửi biên nhận. Khi capture hoặc ghi trạng thái thất bại, mã hiện tại cố gắng **nhả giữ tồn kho**; nếu gửi thông báo thất bại thì không nhả tồn kho. Đây là **hợp đồng quan sát của ví dụ**, không khẳng định quy trình thanh toán này đủ an toàn trong hệ thống thực tế.

```ts
type Order = {
  id: string;
  amountCents: number;
};

type Dependencies = {
  stock: {
    reserve(orderId: string): Promise<void>;
    release(orderId: string): Promise<void>;
  };
  payment: {
    capture(
      orderId: string,
      amountCents: number
    ): Promise<{ transactionId: string }>;
  };
  orders: {
    markPaid(orderId: string, transactionId: string): Promise<void>;
  };
  notifications: {
    sendReceipt(orderId: string): Promise<void>;
  };
};

function validateOrder(order: Order): void {
  if (!order.id || !Number.isInteger(order.amountCents)
      || order.amountCents <= 0) {
    throw new Error("Invalid order");
  }
}

async function confirmOrder(
  order: Order,
  deps: Dependencies
): Promise<void> {
  validateOrder(order);
  await deps.stock.reserve(order.id);

  try {
    const payment = await deps.payment.capture(
      order.id,
      order.amountCents
    );
    await deps.orders.markPaid(order.id, payment.transactionId);
  } catch (error) {
    await deps.stock.release(order.id);
    throw error;
  }

  await deps.notifications.sendReceipt(order.id);
}
```

Mã không quá dài để viết ví dụ, nhưng thể hiện đúng rủi ro của một Long Method thực tế: có **chuỗi phụ thuộc, lời gọi I/O, vùng bắt lỗi và bước hậu xử lý**. Trong phiên bản dài hơn, những đoạn này còn có thể xen nhiều nhánh và phép tính.

### Lập “hợp đồng dấu vết” trước khi sửa

Đặt ký hiệu:

- `V`: kiểm tra đơn; `R`: giữ tồn kho; `C`: capture thanh toán.
- `P`: ghi đơn đã thanh toán; `U`: nhả giữ tồn kho; `N`: gửi thông báo.
- “Lỗi trả ra” là Promise bị reject với ngoại lệ tương ứng.

| Tình huống | Dấu vết dự kiến | Kết quả và lưu ý |
| --- | --- | --- |
| Tất cả thành công | `V → R → C → P → N` | Hoàn tất không lỗi |
| Đơn không hợp lệ | `V` | Throw `Invalid order`, không gọi I/O |
| `reserve` lỗi | `V → R` | Lỗi reserve ra caller; `U` không được gọi vì reserve ở ngoài `try` |
| `capture` lỗi | `V → R → C → U` | Nếu release thành công, ném lại lỗi capture; không ghi paid, không gửi mail |
| `markPaid` lỗi | `V → R → C → P → U` | Nếu release thành công, ném lại lỗi markPaid; không gửi mail |
| `sendReceipt` lỗi | `V → R → C → P → N` | Lỗi thông báo ra caller; không release vì `N` ở ngoài `try` |
| Release cũng lỗi | `V → R → C/P → U` | Lỗi release thay thế lỗi gốc trong cách viết `catch` hiện tại |

**Điểm cần nói rõ:** nếu capture đã thành công nhưng `markPaid` thất bại, giải phóng tồn kho **không tự hoàn tiền**. Đây có thể là lỗ hổng của quy trình thanh toán hiện tại; cần mở một thay đổi nghiệp vụ/thiết kế riêng để xử lý giao dịch từng phần, tính idempotent và đối soát. Không tự thêm refund/retry trong bước refactoring đang được đánh giá là “giữ nguyên hành vi”.

### Vùng `try/catch` là một phần của hợp đồng

Trong ví dụ, `R` nằm **trước** `try`, `C` và `P` nằm **bên trong**, `N` nằm **sau**. Chỉ cần đưa `N` vào `try` là một lỗi notification cũng kích hoạt `U`; đưa `P` ra ngoài có thể bỏ qua release khi lưu đơn thất bại. Tên hàm phụ không thể thay cho việc hiểu ranh giới xử lý lỗi.

## 4. Tách có kiểm soát: giữ thứ tự và phạm vi lỗi

Một cách tách phù hợp là đưa khối capture và ghi trạng thái vào một hàm có tên, trong khi **giữ `await` và `try/catch` tại nơi đang điều phối**:

```ts
async function captureAndMarkPaid(
  order: Order,
  deps: Dependencies
): Promise<void> {
  const payment = await deps.payment.capture(
    order.id,
    order.amountCents
  );
  await deps.orders.markPaid(order.id, payment.transactionId);
}

async function confirmOrder(
  order: Order,
  deps: Dependencies
): Promise<void> {
  validateOrder(order);
  await deps.stock.reserve(order.id);

  try {
    await captureAndMarkPaid(order, deps);
  } catch (error) {
    await deps.stock.release(order.id);
    throw error;
  }

  await deps.notifications.sendReceipt(order.id);
}
```

So với phiên bản ban đầu:

1. `validateOrder` vẫn chạy trước mọi I/O.
2. `reserve` vẫn được chờ trước khi bắt đầu capture.
3. `captureAndMarkPaid` thực hiện **tuần tự** `capture` rồi `markPaid`; hàm gọi vẫn **await** Promise của nó trong cùng `try`.
4. Ngoại lệ của `capture` hoặc `markPaid` vẫn đi tới cùng `catch`, nơi release rồi ném lại lỗi.
5. Notification vẫn chỉ chạy sau khi cả hai bước trong `try` hoàn tất, ngoài vùng bù trừ.

Việc tên `captureAndMarkPaid` mô tả đúng hai thao tác giúp đọc nhanh, nhưng **bằng chứng về tương đương hành vi** đến từ phân tích thứ tự và test ở phần tiếp theo.

### Khi nào nên tách tiếp?

Nếu hai bước thanh toán và ghi đơn có các chính sách độc lập, có thể tách sâu hơn thành các cộng tác viên có hợp đồng rõ. Tuy nhiên, lúc đó cần kiểm chứng thêm việc truyền `transactionId`, vị trí commit và rollback, chính sách retry, timeout và ranh giới transaction. Một hàm con chỉ chứa một dòng chuyển tiếp không tự làm thiết kế tốt hơn.

## 5. Các lỗi refactoring tinh vi dù “happy path” vẫn chạy

### 5.1. Quên `await`: gửi thông báo trước khi xác nhận xong

```ts
try {
  captureAndMarkPaid(order, deps); // Sai: Promise không được await
} catch (error) {
  await deps.stock.release(order.id);
  throw error;
}
await deps.notifications.sendReceipt(order.id);
```

`captureAndMarkPaid` là hàm `async`: lỗi bên trong làm Promise reject; `try/catch` phía trên không bắt được rejection nếu không `await` hoặc `return` Promise ở ranh giới thích hợp. Notification có thể chạy khi việc ghi trạng thái còn chưa xong. Việc gắn `void` trước lời gọi chỉ thừa nhận không chờ, không khắc phục sai thứ tự.

### 5.2. Chạy song song những bước vốn có phụ thuộc

```ts
// Sai: chưa bảo đảm giữ tồn kho xong trước khi capture.
await Promise.all([
  deps.stock.reserve(order.id),
  deps.payment.capture(order.id, order.amountCents)
]);
```

`Promise.all` cho phép hai lời gọi khởi chạy cùng thời điểm, và việc một Promise reject **không tự hủy** thao tác khác đang chạy. Nếu thanh toán cần dựa vào giữ tồn kho thành công, hai bước không độc lập. Chỉ chuyển sang song song khi nghiệp vụ cho phép và đã thiết kế cách xử lý lỗi một phần.

Tương tự, đổi vòng `for...of` có `await` thành `items.map(async ...)` mà không chờ tổng thể có thể khiến hàm kết thúc trước các thao tác con; dùng `Promise.all` sẽ đổi trình tự và mức đồng thời, có thể ảnh hưởng khóa, giới hạn tốc độ và side effect.

### 5.3. Vô tình mở rộng hoặc thu hẹp vùng bắt lỗi

```ts
try {
  await captureAndMarkPaid(order, deps);
  await deps.notifications.sendReceipt(order.id);
} catch (error) {
  await deps.stock.release(order.id);
  throw error;
}
```

Ở đây notification lỗi sẽ khiến hệ thống release tồn kho mặc dù đơn đã được ghi paid. Đó là **hành vi khác**, dù trong đường thành công người dùng không nhận ra. Ngược lại, nếu chỉ bao `capture` trong `try`, lỗi của `markPaid` sẽ không còn được xử lý theo nhánh release trước kia.

### 5.4. Nuốt lỗi hoặc thay đổi lỗi mà caller nhận

```ts
try {
  await captureAndMarkPaid(order, deps);
} catch (error) {
  await deps.stock.release(order.id);
  return; // Sai nếu trước đó bắt buộc báo lỗi cho caller.
}
```

`return` khiến hàm hoàn tất thành công về mặt Promise, trong khi hệ thống chưa xác nhận đơn. Đổi `throw error` thành `throw new Error("Failed")` có thể làm mất loại lỗi, mã lỗi và dữ liệu mà caller phụ thuộc. Nếu chủ đích chuẩn hóa lỗi, cần có hợp đồng, test và phạm vi thay đổi riêng.

### 5.5. `finally` và lỗi khi cleanup

```ts
try {
  await doWork();
} finally {
  await cleanup();
}
```

`finally` chạy khi thoát vùng `try`, kể cả có `throw` hoặc `return`; nhưng nếu `cleanup()` ném lỗi, lỗi cleanup có thể **thay thế** lỗi của `doWork()`. Một `return` trong `finally` còn có thể che lỗi hoặc giá trị trả về trước đó. Khi chuyển cleanup giữa `catch` và `finally`, cần hỏi: cleanup có phải thực hiện cả trên đường thành công không? Lỗi nào phải tới caller? Thứ tự log và giải phóng tài nguyên có thay đổi không?

### 5.6. Đổi thời điểm tính toán hoặc số lần đọc trạng thái

```ts
// Nếu loadRate() đọc cấu hình ngoài, hai cách có thể khác hành vi:
const rate = await loadRate();
await deps.stock.reserve(order.id);
const amount = applyRate(order, rate);

// Sau khi tách nhưng vô tình đổi thứ tự:
await deps.stock.reserve(order.id);
const amount = applyRate(order, await loadRate());
```

Nếu tỷ lệ thay đổi giữa hai thời điểm, giá trị có thể khác. Các lời gọi `Date.now()`, random, tạo ID, đọc DB, bộ đếm metrics hoặc `getter` có tác dụng phụ cũng không thể tùy tiện di chuyển. Khi tách, truyền **snapshot cần giữ** vào hàm con và kiểm tra xem trước đó snapshot được lấy lúc nào.

### 5.7. Di chuyển tác dụng phụ vào hàm tưởng là thuần

Một hàm tên `calculateTotal` nhưng lại ghi cơ sở dữ liệu hoặc phát event dễ khiến caller gọi thử để lấy giá trị và tạo tác dụng phụ lặp. Cần phân biệt `calculate...` (tính toán), `load...` (đọc), `reserve...`/`capture...` (thay đổi trạng thái). Đặt tên theo ý định giúp người đọc nhận ra thời điểm nguy hiểm, nhưng **đổi tên không xóa tác dụng phụ**.

## 6. Kiểm chứng bằng characterization test và dấu vết sự kiện

**Characterization test** ghi lại hành vi hiện hữu để hỗ trợ refactoring, kể cả khi hành vi đó chưa phải thiết kế lý tưởng. Trước khi dựa vào nó làm “chuẩn”, cần hỏi người sở hữu nghiệp vụ xem có hành vi sai đã biết hay không. Nếu có, nên tách việc sửa lỗi khỏi thay đổi cấu trúc.

Để quan sát thứ tự, tạo fake dependency ghi lại tên thao tác thay vì gọi hệ thống thật:

```ts
type Step = "reserve" | "capture" | "markPaid" | "release" | "notify";

function fakeDependencies(
  events: string[],
  failAt?: Step
): Dependencies {
  const record = (step: Step): void => {
    events.push(step);
    if (step === failAt) {
      throw new Error(`${step} failed`);
    }
  };

  return {
    stock: {
      async reserve() { record("reserve"); },
      async release() { record("release"); }
    },
    payment: {
      async capture() {
        record("capture");
        return { transactionId: "TX-1" };
      }
    },
    orders: {
      async markPaid() { record("markPaid"); }
    },
    notifications: {
      async sendReceipt() { record("notify"); }
    }
  };
}
```

Các test sau minh họa với **Vitest**. `Order`, `Dependencies`, `confirmOrder` và `fakeDependencies` được định nghĩa ở các đoạn code trước, hoặc được import trong một dự án thực tế.

```ts
import { describe, expect, it } from "vitest";

const validOrder: Order = { id: "O-1", amountCents: 1500 };

describe("confirmOrder: observable trace", () => {
  it("giữ đúng thứ tự trên đường thành công", async () => {
    const events: string[] = [];
    await confirmOrder(validOrder, fakeDependencies(events));
    expect(events).toEqual(["reserve", "capture", "markPaid", "notify"]);
  });

  it("capture lỗi: release rồi chuyển lỗi lên caller", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "capture"))
    ).rejects.toThrow("capture failed");
    expect(events).toEqual(["reserve", "capture", "release"]);
  });

  it("ghi paid lỗi: vẫn release, không gửi notification", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "markPaid"))
    ).rejects.toThrow("markPaid failed");
    expect(events).toEqual(["reserve", "capture", "markPaid", "release"]);
  });

  it("notification lỗi: không release vì nằm ngoài try", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "notify"))
    ).rejects.toThrow("notify failed");
    expect(events).toEqual(["reserve", "capture", "markPaid", "notify"]);
  });

  it("reserve lỗi: không gọi capture hoặc release", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "reserve"))
    ).rejects.toThrow("reserve failed");
    expect(events).toEqual(["reserve"]);
  });

  it("đơn không hợp lệ: không gây tác dụng phụ", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder({ id: "", amountCents: 0 }, fakeDependencies(events))
    ).rejects.toThrow("Invalid order");
    expect(events).toEqual([]);
  });
});
```

**Lưu ý về test:** Dấu vết fake giúp phát hiện thay đổi số lần/thứ tự lời gọi và cách truyền lỗi. Nó chưa chứng minh tính đúng của transaction thật, tính idempotent, thứ tự event trên mạng hoặc cách một thư viện xử lý timeout. Nếu cần kiểm chứng các yếu tố đó, bổ sung **integration/contract test** với cơ chế kiểm soát lỗi, transaction, message broker hoặc gateway mô phỏng phù hợp.

### Các nhánh cần bổ sung tùy bối cảnh

| Nhánh | Nên kiểm tra thêm | Vì sao |
| --- | --- | --- |
| Cleanup/release thất bại | Lỗi nào tới caller, trạng thái tồn kho sau lỗi | Tránh che lỗi gốc mà không chủ ý |
| Retry capture | Số lần gọi và khóa idempotency có giữ nguyên? | Tránh thanh toán trùng |
| Timeout/cancellation | Đã bắt đầu side effect nào? Có được phép hủy/tiếp tục không? | Timeout không chắc thao tác bên ngoài chưa thành công |
| DB transaction | Commit/rollback có cùng phạm vi? | Đẩy logic qua biên transaction có thể đổi tính nguyên tử |
| Nhiều request đồng thời | Khóa, thứ tự cập nhật, race condition | Unit test tuần tự không phát hiện tất cả race |
| Trạng thái mutable | Hàm con có nhận cùng object hay bản sao? | Copy/mutation có thể làm kết quả khác |
| Metrics/log/audit | Sự kiện bắt buộc xuất hiện bao nhiêu lần, lúc nào | Đây có thể là tác dụng phụ theo hợp đồng vận hành |

## 7. Quy trình thực hiện và xác minh sau khi tách

```mermaid
flowchart TD
    A["Chọn Long Method và mục tiêu đọc hiểu"] --> B["Đánh dấu pure / read / write / async / throw"]
    B --> C["Vẽ thứ tự và ranh giới try-catch-transaction"]
    C --> D["Chốt trace và test cho đường thành công/thất bại"]
    D --> E["Extract từng khối có tên, giữ await và dữ liệu"]
    E --> F["Chạy test, so sánh trace, lỗi và side effects"]
    F --> G{"Hành vi quan sát có tương đương?"}
    G -- "Chưa" --> H["Chỉnh lại ranh giới hoặc hoàn tác bước tách"]
    H --> E
    G -- "Có" --> I["Đánh giá thiết kế, test thực tế và ghi nhận rủi ro"]
```

### Bước 1 — Chọn phạm vi nhỏ, phát biểu mục tiêu

Ví dụ: “Đọc được luồng capture và ghi đơn trong một hàm có tên, đồng thời giữ nguyên cách xử lý lỗi và thứ tự notification”. Không đặt mục tiêu “giảm từ 150 dòng xuống 20 dòng” làm điều kiện thành công duy nhất.

### Bước 2 — Đánh dấu mọi ranh giới hành vi

Với mỗi bước, ghi loại thao tác, dữ liệu đầu vào/đầu ra, `await`, đối tượng có thể mutate, thời điểm lấy cấu hình, lỗi có thể xảy ra và vùng bắt lỗi. Nếu dùng transaction, xác định rõ transaction được mở/commit/rollback ở đâu. Đặc biệt đọc các lệnh `return`, `throw`, `break`, `continue`, `finally` hoặc callback nằm giữa hàm dài.

### Bước 3 — Đặc tả các tình huống quan trọng

Viết bảng gồm **điều kiện → thứ tự tác dụng phụ → lỗi/giá trị trả về**. Bao gồm lỗi tại từng bước I/O, không chỉ “happy path”. Tạo test với fake để ghi dấu vết và test hợp đồng/integration cho phần cần xác thực bằng hệ thống thật.

### Bước 4 — Tách từng khối có nghĩa

Ưu tiên tách đoạn có đầu vào/đầu ra rõ, ít biến dùng chung. Giữ các lệnh `await` trong cùng mối quan hệ trước–sau. Nếu cần trích nhiều giá trị ra khỏi khối, trả về một object có tên trường cụ thể thay vì phụ thuộc vào biến mutable ngoài. Không nhân tiện sửa quy tắc retry, chuyển API call thành `Promise.all` hoặc đổi loại lỗi.

### Bước 5 — So sánh trên cả thành công lẫn thất bại

Chạy test có ý nghĩa sau mỗi bước tách. Đối chiếu trace lời gọi, số lần gọi, kết quả, loại lỗi, lỗi gốc, trạng thái tài nguyên, payload và thứ tự event. Nếu phản hồi khác, tìm ra ranh giới đã đổi rồi sửa/hoàn tác chính bước đó; đừng cố làm test “xanh” bằng cách thay kỳ vọng mà chưa có lý do nghiệp vụ.

### Bước 6 — Kiểm tra kết quả thiết kế

Hỏi: người đọc có hiểu luồng chính nhanh hơn không? Những hàm được trích ra có **một trách nhiệm** và tên phản ánh hành vi không? Có phải truyền quá nhiều biến qua nhiều tầng mới hay tạo phụ thuộc vòng không? Long Method được tách ra nhưng biến thành hàng chục hàm gọi qua lại có thể còn khó bảo trì hơn.

## 8. Liên hệ với các code smell khác

| Dấu hiệu | Liên hệ tới việc kiểm chứng sau tách | Quyết định cần thận trọng |
| --- | --- | --- |
| **Long Method** | Có nhiều bước đan xen, dễ đặt sai `await`/`try` khi trích xuất | Extract Function với trace/test bảo vệ |
| **Large Class** | Một lớp ôm cả chính sách, I/O và bù trừ | Có thể tách trách nhiệm, nhưng phải giữ invariant và transaction |
| **Feature Envy** | Hàm mới đọc sâu dữ liệu của cộng tác viên | Cân nhắc Move Method/domain policy, tránh đổi thời điểm đọc |
| **Duplicate Code** | Hai nơi sao chép quy trình capture hoặc cleanup | Chỉ gom khi thứ tự, lỗi và bù trừ có cùng hợp đồng |
| **Shotgun Surgery** | Mỗi đổi quy tắc lỗi phải sửa nhiều pipeline | Có thể gom chính sách; đừng gom các luồng khác ngữ nghĩa |

Một Long Method có tác dụng phụ phức tạp cần refactor theo **bối cảnh và bằng chứng**, chứ không đơn thuần theo ngưỡng số dòng hay điểm cyclomatic complexity. Những chỉ số đó giúp tìm ứng viên; chúng không xác nhận đã bảo toàn thứ tự hoặc đường đi ngoại lệ.

## 9. Bài tập vận dụng

### Bài tập 1 — Tìm lỗi khi tách

Một lập trình viên chuyển `await captureAndMarkPaid(order, deps)` thành `captureAndMarkPaid(order, deps)`, sau đó thấy test “kết thúc không lỗi” vẫn xanh. Hãy nêu **hai hành vi sai** có thể xảy ra và viết một test phát hiện.

**Gợi ý:** Notification có thể gửi trước khi markPaid; rejection từ hàm con có thể không đi vào catch nên không release tồn kho. Fake có Promise được điều khiển để giữ bước capture đang chờ sẽ giúp quan sát thiếu `await` một cách ổn định.

### Bài tập 2 — Phạm vi xử lý ngoại lệ

Người refactor chuyển `sendReceipt` vào trong `try` để “gom các bước”. Khi mail gateway lỗi, chương trình release tồn kho. Điều này có tương đương bản gốc không? Cần sửa ở đâu?

**Gợi ý:** Không tương đương. Giữ notification sau vùng catch xử lý lỗi capture/markPaid, hoặc thiết kế lại chính sách bù trừ có chủ đích với test nghiệp vụ riêng.

### Bài tập 3 — Lỗi thứ cấp che lỗi gốc

Capture thất bại với `PaymentDeclined`; khi vào catch, release cũng thất bại với `InventoryUnavailable`. Với code ví dụ, caller quan sát lỗi nào? Nếu sản phẩm yêu cầu ghi nhận cả hai lỗi, cần lưu ý gì?

**Gợi ý:** Rejection từ `release` thay thế lỗi capture. Muốn giữ cả hai, cần thiết kế rõ cách tổng hợp lỗi, ghi log/audit và cách caller xử lý; đó là thay đổi hợp đồng, không tự ý cài trong bước refactoring.

### Bài tập 4 — Khi nào song song hóa an toàn?

Một hàm tuần tự ghi audit log và cập nhật bảng tổng hợp sau khi thanh toán thành công. Có thể đặt hai lời gọi trong `Promise.all` để “tối ưu” không?

**Gợi ý:** Chỉ khi không có phụ thuộc thứ tự, cùng cho phép chạy đồng thời và đã thiết kế xử lý lỗi một phần. Phải kiểm tra audit là dữ liệu bắt buộc trước khi update hay chỉ là tác vụ không ảnh hưởng tính đúng; `Promise.all` không rollback thao tác đã hoàn tất.

### Mẫu phiếu kiểm chứng khi review PR

```text
Long Method:           confirmOrder
Khối được tách:        captureAndMarkPaid
Mục tiêu:              Đặt tên cho chuỗi capture -> markPaid
Hợp đồng giữ nguyên:   V -> R -> C -> P -> N (khi thành công)
Ngoại lệ giữ nguyên:   C/P lỗi -> U -> throw; N lỗi -> throw, không U
Ranh giới await:       reserve trước capture, markPaid trước notify
Trạng thái cần giữ:    orderId, amountCents, transactionId, trạng thái đơn
Test đã viết:          success, validation, reserve/capture/markPaid/notify fail
Rủi ro còn lại:        release fail, timeout, partial capture, transaction
Kết quả:               So sánh trace/exception/side effects trước và sau
Quyết định:            Chỉ chấp nhận nếu hợp đồng vẫn tương đương
```

## Ghi nhớ

Khi tách **Long Method**, hãy bảo vệ **giá trị trả về, thứ tự thực thi, tác dụng phụ, số lần gọi, đường đi ngoại lệ và ranh giới transaction**. Đặc biệt, `await` và phạm vi `try/catch/finally` không phải chi tiết trình bày: di chuyển chúng có thể đổi hành vi trên các nhánh lỗi. Xác định giả thuyết từ mã và ngữ cảnh, ghi dấu vết bằng test, thực hiện từng refactoring nhỏ rồi kiểm chứng lại. Nếu phát hiện một quy trình nghiệp vụ vốn không an toàn, hãy ghi nhận và xử lý bằng thay đổi có chủ đích; **một refactoring tốt làm mã dễ hiểu hơn trong khi không âm thầm thay đổi điều hệ thống đang làm**.
