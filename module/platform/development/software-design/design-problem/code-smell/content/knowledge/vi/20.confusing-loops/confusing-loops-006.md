# Kiểm chứng thứ tự, dừng sớm, tác dụng phụ và xử lý dữ liệu rỗng

Một vòng lặp có thể chỉ dài vài dòng nhưng vẫn khó hiểu hơn một phương thức dài. Người đọc phải suy ra **phần tử nào được xét trước**, **khi nào việc duyệt kết thúc**, **những hành động nào đã xảy ra trước lúc kết thúc**, và **điều gì được trả về khi danh sách không có phần tử phù hợp**. Khi thay `for` bằng `find`, `filter`, `reduce` hay một chuỗi bất đồng bộ mà không hiểu bốn điều đó, mã có thể trông gọn hơn nhưng hành vi đã thay đổi.

Ví dụ, một yêu cầu “chọn đơn đủ điều kiện đầu tiên” không cho phép ngầm đổi sang “chọn một đơn bất kỳ”, và “chỉ giữ hàng một lần” không giống “thử giữ hàng trong mọi callback rồi lấy kết quả đầu tiên hoàn tất”. Vấn đề là **ngữ nghĩa của vòng lặp**, không phải việc dùng hay không dùng cú pháp hiện đại.

Bài này thuộc chương **Vòng lặp khó hiểu** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong phạm vi học nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, ta sẽ rèn cách tìm rủi ro về trách nhiệm và bảo trì bằng **ngữ cảnh sử dụng, test và chỉ số**, rồi chọn refactoring phù hợp thay vì biến đổi vòng lặp một cách máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **thứ tự đầu vào**, **thứ tự ưu tiên nghiệp vụ**, **thứ tự gọi side effect** và **thứ tự hoàn tất của tác vụ bất đồng bộ**.
- Phát hiện khi `sort` tại chỗ làm thay đổi dữ liệu đầu vào, khi một điều kiện so sánh thiếu cách xử lý hòa và khi nguồn dữ liệu không cam kết thứ tự.
- Hiểu khác biệt giữa `break`, `continue`, `return`, `find`, `some`, `every`, `filter`, `reduce` và `forEach`.
- Giải thích tại sao `forEach(async ...)` thường **không chờ** các callback bất đồng bộ và không thể dùng `return` trong callback để thoát vòng lặp ngoài.
- Kiểm tra vòng lặp có tác dụng phụ: ghi database, giữ tồn kho, phát event, gọi API, thay mảng đang duyệt hoặc cập nhật trạng thái dùng chung.
- Quy định rõ hành vi của **danh sách rỗng**, **không tìm được phần tử phù hợp**, **dữ liệu thiếu** và **kết quả lỗi**.
- Tạo test bắt các lỗi về thứ tự, dừng sớm, retry, concurrency và dữ liệu rỗng, không chỉ kiểm tra happy path.
- Chọn `Extract Function`, `Separate Query from Modifier`, `Replace Loop with Pipeline` hoặc giữ vòng lặp tường minh tùy mức độ dễ hiểu và hợp đồng.

## 2. Bốn câu hỏi phải trả lời trước khi sửa một vòng lặp

| Câu hỏi | Ví dụ trong nghiệp vụ | Điều có thể sai nếu suy đoán |
| --- | --- | --- |
| **Thứ tự nào?** | Ưu tiên đơn tạo sớm nhất, khi bằng nhau chọn ID nhỏ hơn | Chọn sai khách, báo giá khác giữa hai lần chạy |
| **Dừng ở đâu?** | Dừng tại đơn đầu tiên đủ điều kiện | Quét tiếp và kích hoạt nhiều thao tác ghi |
| **Tác dụng phụ nào?** | Chỉ giữ kho cho đúng một đơn sau khi đã chọn | Ghi nhiều lần, gửi thông báo trước khi commit |
| **Rỗng có nghĩa gì?** | Không có đơn hợp lệ thì trả `null` và không ghi | Ném lỗi không rõ, mặc định sai, phát sự kiện rỗng |

Bốn câu hỏi có quan hệ với nhau. Chẳng hạn, nếu vòng lặp dừng sớm, nó sẽ không đọc các phần tử sau. Điều đó có thể đúng với yêu cầu tìm “phần tử đầu tiên”, nhưng **không đúng** nếu hợp đồng yêu cầu phát hiện tất cả dữ liệu không hợp lệ trước khi ghi.

Một bản refactoring chỉ “bớt vài dòng” nhưng đổi một trong bốn câu trả lời là **thay đổi hành vi**, cần lý do và test riêng.

## 3. Tình huống xuyên suốt: chọn đơn tiếp theo để giữ hàng

Giả sử một worker nội bộ nhận danh sách đơn đang chờ điều phối. Bài toán đơn giản hóa:

1. Chỉ xét đơn có trạng thái `READY`.
2. Đơn phải có ít nhất một dòng hàng và mọi số lượng phải là số nguyên dương an toàn.
3. Chọn **đơn được tạo sớm nhất** theo `createdAtEpochMs`.
4. Nếu hai đơn có cùng thời điểm, chọn `id` theo thứ tự từ điển xác định.
5. **Chỉ thử giữ tồn kho cho một đơn được chọn**. Nếu giữ hàng thất bại, lần xử lý này trả lỗi; **không tự chuyển sang đơn kế tiếp**.
6. Nếu danh sách không có ứng viên đủ điều kiện, trả `null` và **không gọi repository ghi**.
7. Không được thay đổi mảng hoặc object đầu vào.

Đây là hợp đồng **giả định để học**, không phải quy tắc sắp hàng của mọi hệ thống. Chính sách thực tế có thể ưu tiên khách VIP, deadline giao, tránh đói tài nguyên (starvation), hoặc thử ứng viên khác nếu giữ kho thất bại. Quan trọng là mô tả điều đó **trước** khi chọn vòng lặp.

### Dữ liệu mẫu

~~~typescript
type CandidateStatus = "READY" | "BLOCKED" | "COMPLETED";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCandidate = Readonly<{
  id: string;
  createdAtEpochMs: number;
  status: CandidateStatus;
  lines: ReadonlyArray<OrderLine>;
}>;

interface InventoryReservation {
  reserve(orderId: string): Promise<void>;
}

const candidates: ReadonlyArray<OrderCandidate> = [
  {
    id: "order-C",
    createdAtEpochMs: 300,
    status: "READY",
    lines: [{ sku: "P-1", quantity: 2 }]
  },
  {
    id: "order-A",
    createdAtEpochMs: 100,
    status: "BLOCKED",
    lines: [{ sku: "P-2", quantity: 1 }]
  },
  {
    id: "order-B",
    createdAtEpochMs: 200,
    status: "READY",
    lines: [{ sku: "P-3", quantity: 1 }]
  }
];

// Kết quả đúng theo hợp đồng: chọn order-B, thử reserve một lần.
~~~

`createdAtEpochMs` trong ví dụ là số biểu diễn thời điểm. Nếu dữ liệu thực lấy từ API/database, cần kiểm tra giá trị hữu hạn, hợp lệ, đồng hồ nguồn và timezone trước khi dùng để ưu tiên.

## 4. Thiết kế có mùi: duyệt, sắp xếp và ghi lẫn vào nhau

Một triển khai dễ viết nhưng khó kiểm chứng:

~~~typescript
async function reserveNextBefore(
  input: OrderCandidate[],
  inventory: InventoryReservation
): Promise<string | null> {
  // sort() thay đổi trực tiếp mảng input.
  input.sort((a, b) => a.createdAtEpochMs - b.createdAtEpochMs);

  let reservedId: string | null = null;

  input.forEach(async order => {
    if (order.status !== "READY" || order.lines.length === 0) {
      return;
    }

    await inventory.reserve(order.id);
    reservedId = order.id;
    return;
  });

  return reservedId;
}
~~~

Những điểm nghi vấn cụ thể:

- `sort` thay đổi chính mảng do caller truyền vào. Nếu caller còn sử dụng thứ tự ban đầu, nó bị thay ngầm.
- Hàm so sánh chỉ dựa vào thời điểm; không nêu cách xử lý khi hai đơn bằng nhau.
- `forEach` gọi callback cho **mọi phần tử**. `return` bên trong callback chỉ thoát callback, **không dừng toàn bộ `forEach`**.
- `forEach` không chờ Promise trả về từ callback `async`. Hàm ngoài có thể trả `null` **trước khi bất kỳ `reserve` nào hoàn tất**.
- Nhiều đơn `READY` có thể cùng gọi `reserve`, trái yêu cầu “chỉ thử một đơn”.
- `reservedId` là trạng thái được callback cập nhật sau các điểm `await`; giá trị cuối có thể phụ thuộc thứ tự hoàn tất, không phải thứ tự ưu tiên.
- Ví dụ chưa kiểm tra số lượng từng dòng; điều kiện “có dòng hàng” không đồng nghĩa mọi dòng đều hợp lệ.

Đây là một ví dụ cố tình sai. **Không dùng đoạn này làm implementation thực tế.**

### 4.1. Bản đồ nguyên nhân lỗi

~~~mermaid
flowchart TD
    A["Nhận danh sách ứng viên"] --> S["sort tại chỗ<br/>đổi input"]
    S --> F["forEach(async callback)"]
    F --> R1["reserve order-B"]
    F --> R2["reserve order-C"]
    F --> O["Hàm ngoài trả kết quả<br/>không đợi callback"]
    R1 --> X["Side effect có thể hoàn tất sau response"]
    R2 --> X
~~~

Sơ đồ minh họa khả năng xảy ra nhiều side effect, không khẳng định lần nào cũng hoàn tất theo thứ tự B rồi C. Với bất đồng bộ, **thứ tự bắt đầu** và **thứ tự hoàn tất** cần được phân biệt.

## 5. Thứ tự: một từ nhưng nhiều hợp đồng khác nhau

### 5.1. Thứ tự mảng không tự là thứ tự ưu tiên nghiệp vụ

~~~typescript
const inputIds = ["order-C", "order-A", "order-B"];
~~~

Thứ tự này có thể phản ánh thời điểm nhận response, thứ tự ghi database, phân trang hoặc một phép query chưa có `ORDER BY`. Nếu yêu cầu “ưu tiên đơn cũ nhất”, không thể coi “phần tử đầu tiên của mảng” là đơn cũ nhất trừ khi **nguồn dữ liệu có hợp đồng bảo đảm**.

Ở SQL, không có `ORDER BY`, thứ tự kết quả **không được cam kết** cho mục đích nghiệp vụ. Khi chọn phần tử đầu tiên trên nhiều trang dữ liệu, cần xét cả thứ tự liên trang, tính ổn định và việc dữ liệu thay đổi giữa các lần lấy trang.

### 5.2. `sort` tại chỗ làm đổi input

~~~typescript
const priorities = [3, 1, 2];
const aliases = priorities;

priorities.sort((a, b) => a - b);

console.log(priorities); // [1, 2, 3]
console.log(aliases);    // [1, 2, 3]: cùng tham chiếu bị thay
~~~

Nếu caller mong mảng còn thứ tự ban đầu cho hiển thị hoặc audit, sắp xếp tại chỗ là **tác dụng phụ không mong đợi**. Một lựa chọn:

~~~typescript
const ordered = [...priorities].sort((a, b) => a - b);
// priorities vẫn là [1, 2, 3] sau ví dụ trước;
// trong code mới, hãy bắt đầu từ mảng gốc chưa bị sort.
~~~

Lưu ý: sao chép mảng bằng spread là **sao chép nông**. Nó ngăn việc thay đổi cấu trúc thứ tự mảng gốc nhưng **không** bảo vệ object con nếu code tiếp tục gán vào thuộc tính của chúng.

### 5.3. Cách xử lý hòa (tie-breaker)

Nếu chỉ so thời điểm:

~~~typescript
orders.sort((a, b) => a.createdAtEpochMs - b.createdAtEpochMs);
~~~

hai đơn có `createdAtEpochMs` bằng nhau được comparator xem là tương đương. JavaScript hiện đại yêu cầu `Array.prototype.sort` ổn định, nên các phần tử hòa giữ thứ tự đầu vào. Nhưng nếu thứ tự đầu vào không được bảo đảm, kết quả **chọn đầu tiên** vẫn có thể thay đổi.

Khi nghiệp vụ cần kết quả xác định giữa các nguồn:

~~~typescript
function compareCandidate(
  a: OrderCandidate,
  b: OrderCandidate
): number {
  const byTime = a.createdAtEpochMs - b.createdAtEpochMs;
  if (byTime !== 0) return byTime;

  // Dùng thứ tự định danh do hợp đồng ví dụ chọn.
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}
~~~

Hợp đồng của comparator này giả định timestamp hữu hạn và đủ nhỏ để hiệu số là số hữu hạn. Trong ứng dụng thật phải kiểm tra các giá trị từ boundary; với ID, nên chọn thứ tự được nghiệp vụ xác nhận, không mặc định mọi ID chuỗi đều đại diện thứ tự tạo đơn.

### 5.4. Thứ tự thực thi và thứ tự hoàn tất không giống nhau

- `for...of` với `await` bên trong thường chạy **tuần tự** theo thứ tự iteration.
- `Promise.all(items.map(async ...))` bắt đầu nhiều tác vụ và cho phép chúng chạy **đồng thời**; mảng kết quả được trả theo **vị trí đầu vào**, nhưng side effect có thể hoàn tất theo **thứ tự khác**.
- Một stream hoặc nguồn event có thể trả phần tử theo thứ tự riêng, không phải thứ tự ưu tiên nghiệp vụ.

Do đó, đổi từ tuần tự sang đồng thời không phải tối ưu hóa trung tính khi các thao tác có side effect hoặc phụ thuộc vào thứ tự.

## 6. Dừng sớm: return, break, continue và callback return

Trong vòng lặp tường minh:

~~~typescript
function firstPositive(values: readonly number[]): number | null {
  for (const value of values) {
    if (value <= 0) {
      continue; // Chỉ bỏ qua phần tử hiện tại.
    }

    return value; // Thoát cả hàm tại phần tử hợp lệ đầu tiên.
  }

  return null;
}
~~~

Từ khóa có nghĩa khác nhau:

| Cấu trúc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `continue` | Bỏ phần xử lý còn lại của vòng hiện tại, sang vòng kế | Bỏ qua đơn `BLOCKED` |
| `break` | Kết thúc vòng lặp gần nhất | Đã tìm được ứng viên và sẽ xử lý sau vòng |
| `return` trong hàm ngoài | Kết thúc cả hàm | Trả ứng viên đầu tiên |
| `return` trong callback `forEach` | Kết thúc **callback của phần tử đó**, không thoát `forEach` | Không thể dùng để dừng duyệt |
| `throw` | Phát lỗi, thoát qua call stack cho tới nơi xử lý | Dữ liệu đầu vào vi phạm hợp đồng |

Một lỗi thường gặp:

~~~typescript
function wrongFirstPositive(values: readonly number[]): number | null {
  let chosen: number | null = null;

  values.forEach(value => {
    if (value > 0) {
      chosen = value;
      return; // Chỉ thoát callback này.
    }
  });

  return chosen; // Số dương cuối cùng, không phải đầu tiên.
}
~~~

Với `[2, 3, 4]`, kết quả là `4`, không phải `2`. Để tìm phần tử đầu tiên, `find` hoặc `for...of` thường diễn đạt đúng hơn.

### 6.1. Dừng sớm có thể là yêu cầu về hiệu năng hoặc ngữ nghĩa

Nếu kiểm tra điều kiện có chi phí I/O lớn, dừng khi thấy phần tử phù hợp tránh các lời gọi không cần thiết. Nhưng ngay cả với điều kiện thuần, khác biệt ngữ nghĩa vẫn quan trọng: nếu nghiệp vụ yêu cầu “phần tử đầu tiên”, việc duyệt hết rồi ghi đè kết quả là sai.

### 6.2. Dừng sớm cũng có thể làm bỏ sót lỗi

Nếu hợp đồng là **“toàn bộ dữ liệu đầu vào phải hợp lệ trước khi giữ hàng”**, dừng ở đơn đầu tiên đủ điều kiện có thể bỏ qua một bản ghi sai schema ở cuối danh sách.

Cần phân biệt hai mục tiêu:

1. **Tìm ứng viên đầu tiên hợp lệ**: có thể bỏ qua những ứng viên không hợp lệ theo policy.
2. **Xác minh toàn bộ batch hợp lệ**: phải kiểm tra mọi bản ghi và có chính sách báo lỗi trước khi ghi.

Cùng vòng lặp nhưng khác mục tiêu sẽ dẫn tới cách xử lý hoàn toàn khác. Đừng thay một batch validator bằng `find` chỉ để ngắn.

## 7. Chọn array method theo hợp đồng

| API | Kết quả | Có dừng sớm? | Trường hợp rỗng |
| --- | --- | --- | --- |
| `find(predicate)` | Phần tử đầu tiên khớp hoặc `undefined` | Có | `undefined` |
| `findIndex(predicate)` | Vị trí đầu tiên khớp hoặc `-1` | Có | `-1` |
| `some(predicate)` | Có ít nhất một phần tử khớp? | Có, khi tìm được | `false` |
| `every(predicate)` | Tất cả phần tử thỏa điều kiện? | Có, khi gặp phần tử sai | `true` |
| `filter(predicate)` | Mảng mọi phần tử khớp, giữ thứ tự đầu vào | Không theo nghĩa tìm một phần tử | `[]` |
| `map(transform)` | Mảng kết quả tương ứng từng phần tử | Không | `[]` |
| `reduce(reducer, initial)` | Một kết quả tích lũy | Duyệt tất cả phần tử được xử lý bình thường | Trả `initial` |
| `reduce(reducer)` | Một kết quả tích lũy không có initial | Duyệt bình thường | **Ném `TypeError`** |
| `forEach(callback)` | `undefined` | Không có `break` | Không gọi callback |
| `for...of` | Điều khiển tùy thân vòng | Có thể `break`/`return` | Không vào vòng |

Bảng giả định các callback thông thường, không tự ném lỗi; các thao tác trên mảng sparse có chi tiết riêng và phải xem hợp đồng dữ liệu. Nếu callback có side effect, **số lần callback được gọi** là một phần hành vi phải bảo vệ.

### 7.1. `find` thích hợp khi cần phần tử đầu tiên

~~~typescript
const firstReady = candidates.find(
  order => order.status === "READY"
);
~~~

Nó không tự sắp theo `createdAtEpochMs`, nên “first” ở đây vẫn là **phần tử đầu tiên theo thứ tự mảng được đưa vào**. Nếu bài toán yêu cầu ưu tiên cũ nhất, phải xác minh nguồn đã được sắp hoặc sắp trên bản sao.

### 7.2. `filter()[0]` không luôn tương đương `find()`

~~~typescript
const firstA = values.find(predicate);
const firstB = values.filter(predicate)[0];
~~~

Nếu `predicate` thuần, mảng ổn định và chỉ quan tâm giá trị đầu tiên, cả hai có thể trả cùng giá trị. Nhưng `filter` thường gọi predicate cho **tất cả phần tử** và tạo mảng mới; `find` dừng sớm. Nếu predicate có log, tăng biến đếm, gọi API hoặc đọc mutable state, thay thế có thể đổi tác dụng phụ và kết quả.

Đừng tối ưu “cho gọn” bằng cách dùng predicate có tác dụng phụ. Trước hết hãy xác định predicate nào là **quyết định thuần**.

### 7.3. `some` và `every` nói về hai câu hỏi khác nhau

~~~typescript
const hasInvalid = lines.some(line => line.quantity <= 0);
const allValid = lines.every(line => line.quantity > 0);
~~~

Với mảng có phần tử, `!hasInvalid` thường tương đương `allValid` theo điều kiện phủ định hợp lệ. Nhưng **đối với mảng rỗng**:

~~~typescript
[].some(() => true);  // false
[].every(() => false); // true
~~~

`every` trên tập rỗng là `true` theo logic “không có phản ví dụ” (*vacuous truth*). Nếu yêu cầu nghiệp vụ là “đơn có ít nhất một dòng và tất cả số lượng hợp lệ”, chỉ `every` **chưa đủ**.

### 7.4. `reduce` không phải lựa chọn mặc định cho mọi vòng lặp

~~~typescript
const sum = [2, 3, 4].reduce((acc, value) => acc + value, 0);
// 9
~~~

`reduce` phù hợp cho phép gấp (fold) có accumulator rõ. Nhưng một `reduce` gom cả kiểm tra điều kiện, cập nhật database, thoát sớm và sửa state bên ngoài thường khó đọc hơn `for...of` có tên từng bước.

Ví dụ không nên dùng để chọn phần tử đầu tiên khi có tác dụng phụ:

~~~typescript
const selected = candidates.reduce<OrderCandidate | null>(
  (found, candidate) => {
    if (found !== null) return found;
    return candidate.status === "READY" ? candidate : null;
  },
  null
);
~~~

Biểu thức cho ra ứng viên đầu tiên theo thứ tự input, nhưng vẫn thực thi reducer cho các phần tử còn lại, dù body có thể chỉ trả `found`. Với mảng lớn hoặc predicate đắt đỏ, `find`/`for...of` rõ hơn. Với side effect, khác biệt càng quan trọng.

## 8. Dữ liệu rỗng: phải chọn ý nghĩa nghiệp vụ trước

Bộ dữ liệu có thể ở nhiều trạng thái:

1. **Không có danh sách** (ví dụ trường JSON thiếu, `undefined`).
2. **Danh sách rỗng hợp lệ** (`[]`).
3. **Có phần tử nhưng không có ứng viên hợp lệ**.
4. **Có phần tử nhưng một hoặc nhiều bản ghi sai schema**.
5. **Không tải được danh sách** vì database/API lỗi.

Năm trường hợp này **không nhất thiết là một**.

### 8.1. Không có đơn để xử lý có thể là kết quả bình thường

Theo hợp đồng ví dụ:

~~~typescript
function selectFirstReady(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  const first = candidates.find(
    order => order.status === "READY"
  );

  return first ?? null;
}
~~~

Hàm này chỉ minh họa ngữ nghĩa không tìm thấy: `[]` trả `null`, chứ không có lỗi. Tuy nhiên, nó chưa xử lý thứ tự ưu tiên và hợp lệ dòng hàng đầy đủ; sẽ được hoàn chỉnh ở phần sau.

### 8.2. `every` với danh sách rỗng có thể che đơn hàng vô nghĩa

~~~typescript
function allQuantitiesPositive(lines: readonly OrderLine[]): boolean {
  return lines.every(
    line => Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
  );
}

allQuantitiesPositive([]); // true
~~~

Nếu đơn phải có **ít nhất một dòng**, sửa hợp đồng:

~~~typescript
function hasValidLines(lines: readonly OrderLine[]): boolean {
  return lines.length > 0 &&
    lines.every(line =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
    );
}
~~~

Ngược lại, trong bài toán “mọi kiểm tra lỗi đều đã vượt qua”, một danh sách kiểm tra rỗng có thể được chấp nhận. Không bắt buộc `every([])` thành `false` ở mọi nơi; phải dựa vào nghĩa nghiệp vụ.

### 8.3. `reduce` không có giá trị khởi tạo sẽ lỗi khi rỗng

~~~typescript
const totals: number[] = [];

// totals.reduce((a, b) => a + b); // TypeError

const sumVnd = totals.reduce(
  (sum, item) => sum + item,
  0
); // 0
~~~

`0` là identity thích hợp cho phép cộng, **nếu** bài toán cho phép tổng của danh sách rỗng là 0. Nhưng một báo cáo “lấy giá giao dịch nhỏ nhất” không nhất thiết có giá trị mặc định 0:

~~~typescript
function minimumOrNull(values: readonly number[]): number | null {
  if (values.length === 0) return null;
  return Math.min(...values);
}
~~~

Đối với dữ liệu rất lớn, spread toàn bộ mảng vào một lời gọi có thể gây giới hạn số đối số; khi đó dùng vòng lặp với accumulator rõ. Đoạn trên chỉ minh họa cách **quy định kết quả rỗng**, không phải công thức cho mọi kích thước.

### 8.4. Không âm thầm biến lỗi tải dữ liệu thành danh sách rỗng

~~~typescript
// Nguy hiểm nếu API lỗi nhưng ta coi như không có đơn:
try {
  return await repository.loadCandidates();
} catch {
  return [];
}
~~~

Nếu thực tế là **dịch vụ không đọc được database**, trả `[]` khiến worker tưởng không còn việc và có thể báo thành công sai. Nên phân biệt “không có bản ghi” với “không thể tải dữ liệu” bằng contract lỗi, retry hoặc trạng thái riêng.

## 9. Thiết kế đúng hơn: tách chọn ứng viên khỏi giữ hàng

Trước tiên xây **hàm chọn thuần**, không gọi repository và không thay input.

~~~typescript
function hasValidLines(
  lines: readonly OrderLine[]
): boolean {
  return lines.length > 0 &&
    lines.every(line =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
    );
}

function compareCandidate(
  a: OrderCandidate,
  b: OrderCandidate
): number {
  const byTime = a.createdAtEpochMs - b.createdAtEpochMs;
  if (byTime !== 0) return byTime;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function selectCandidate(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  const ordered = [...candidates].sort(compareCandidate);

  for (const candidate of ordered) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    return candidate; // Dừng tại ứng viên đầu tiên hợp lệ.
  }

  return null;
}
~~~

Các đoạn code trong bài giả định `id` là chuỗi hợp lệ, `createdAtEpochMs` là số hữu hạn và `lines` có đúng schema. Trong ứng dụng thật, **validate dữ liệu tại ranh giới nhập** trước khi gọi hàm. Nếu mỗi candidate có các thông tin nhạy cảm hoặc mutable ở object con, việc sao chép mảng không bảo đảm bất biến sâu; ở đây hàm chỉ đọc nên không mutate object con.

Những điểm tốt hơn:

- `[...candidates]` tránh việc `sort` đổi thứ tự của mảng gốc.
- Comparator công bố **thứ tự ưu tiên và tie-breaker**.
- `hasValidLines` xử lý rõ **mảng rỗng** và số lượng không hợp lệ.
- `continue` bỏ qua ứng viên không đạt điều kiện.
- `return` kết thúc ngay tại **ứng viên đầu tiên**.
- Không có tác dụng phụ nghiệp vụ khi đánh giá điều kiện.

### 9.1. Lệnh giữ kho được đặt sau khi chọn

~~~typescript
async function reserveNextOrder(
  candidates: readonly OrderCandidate[],
  inventory: InventoryReservation
): Promise<string | null> {
  const selected = selectCandidate(candidates);
  if (selected === null) {
    return null;
  }

  await inventory.reserve(selected.id);
  return selected.id;
}
~~~

Hàm này thỏa hợp đồng giả định: chỉ **thử giữ một đơn**; nếu không có đơn phù hợp thì không ghi; nếu `reserve` lỗi thì lỗi lan ra ngoài và **không thử ứng viên tiếp theo**.

Đây vẫn chỉ là ví dụ về **vị trí side effect**. Khi chạy thật, việc nhiều worker cùng thấy một đơn rồi cùng giữ kho phải được chống trùng bằng **transaction, lock, optimistic concurrency hoặc idempotency** tại persistence/Inventory boundary.

### 9.2. Sơ đồ trước và sau

~~~mermaid
flowchart LR
    A["Danh sách candidates"] --> B["Sao chép/sắp xếp xác định"]
    B --> C["Duyệt và kiểm tra thuần"]
    C --> D{"Tìm được đơn?"}
    D -->|"Không"| N["Trả null<br/>không ghi"]
    D -->|"Có"| E["reserve(selected.id)<br/>một lần"]
    E --> F["Trả ID sau khi thành công"]
    E -->|"Lỗi"| G["Lan lỗi<br/>không tự fallback"]
~~~

Sơ đồ minh họa ranh giới giữa **query chọn ứng viên** và **command giữ kho**. Không cần tách thành nhiều service hoặc microservice nếu một vài hàm rõ nghĩa đã đủ.

## 10. Một thay đổi nhỏ nhưng có thể đổi hành vi: thứ tự validation

Trong phiên bản mới, hàm `selectCandidate` bỏ qua các ứng viên có dòng hàng không hợp lệ. Điều đó phù hợp với hợp đồng ví dụ “chọn đơn đủ điều kiện” nhưng **không** phù hợp với mọi bài toán.

Giả sử hệ thống phải bảo đảm **mọi bản ghi trong batch đều hợp lệ về schema** trước khi thực hiện lệnh ghi. Khi đó nên có bước validation riêng:

~~~typescript
function assertCandidateBatchWellFormed(
  candidates: readonly OrderCandidate[]
): void {
  for (const candidate of candidates) {
    if (!Number.isFinite(candidate.createdAtEpochMs)) {
      throw new Error("Invalid creation time");
    }

    if (!candidate.id) {
      throw new Error("Missing order ID");
    }

    if (!Array.isArray(candidate.lines)) {
      throw new Error("Missing order lines");
    }
  }
}
~~~

Đây chỉ là kiểm tra schema tối thiểu cho dữ liệu minh họa. Nếu cần kiểm tra tất cả quantity, trạng thái hoặc duplicate ID theo hợp đồng, phải bổ sung. Điều cốt lõi là **tách lỗi dữ liệu không hợp lệ khỏi tình huống một ứng viên hợp lệ nhưng không đủ điều kiện nghiệp vụ**.

### 10.1. Kiểm tra toàn bộ và tìm phần tử đầu tiên có mục tiêu khác

~~~typescript
function validateThenSelect(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  assertCandidateBatchWellFormed(candidates);
  return selectCandidate(candidates);
}
~~~

Bây giờ một bản ghi sai schema ở cuối batch có thể gây lỗi **trước khi chọn**. Đó là hành vi đúng **chỉ khi yêu cầu nghiệp vụ đã quy định**. Nếu luồng xử lý cho phép bỏ qua từng bản ghi hỏng và ghi log để xử lý sau, cách làm này không phù hợp.

Không thể khẳng định mọi refactoring từ vòng lặp sang pipeline đều giữ nguyên hành vi nếu **thời điểm phát hiện lỗi, thứ tự validate và thời điểm side effect** thay đổi.

## 11. forEach với async/await: bẫy phổ biến

Xem:

~~~typescript
async function notifyOrdersWrong(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  orderIds.forEach(async id => {
    await notify(id);
  });
  // Hàm không đợi các Promise của callback hoàn tất.
}
~~~

`forEach` bỏ qua Promise của callback. Hàm ngoài có thể hoàn tất khi các thông báo còn đang chạy. Exception/rejection của callback cũng không đi theo đường lỗi mà caller thường chờ từ `notifyOrdersWrong`.

### 11.1. Khi cần chạy tuần tự

~~~typescript
async function notifyOrdersSequentially(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  for (const id of orderIds) {
    await notify(id);
  }
}
~~~

Hợp đồng của ví dụ này: **chờ thông báo hiện tại thành công rồi mới bắt đầu thông báo kế tiếp**; nếu một thông báo lỗi, hàm dừng ở đó và lan lỗi. Điều này có thể quan trọng với thứ tự hoặc giới hạn của API.

### 11.2. Khi có thể chạy đồng thời

~~~typescript
async function notifyOrdersConcurrently(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  await Promise.all(orderIds.map(id => notify(id)));
}
~~~

Các tác vụ được bắt đầu mà không chờ từng tác vụ trước. `Promise.all` trả kết quả theo **vị trí đầu vào** nếu thành công, nhưng **không** bảo đảm side effect hoàn tất theo thứ tự đó.

Khi một Promise thất bại, `Promise.all` reject; các tác vụ khác **không tự động bị hủy** và có thể tiếp tục gây side effect. Nếu quy trình cần dừng mọi thao tác khi có lỗi, phải thiết kế khả năng hủy/bù trừ hoặc không chạy đồng thời.

### 11.3. Khi cần xử lý hết rồi thu thập lỗi

Có thể xem xét `Promise.allSettled` hoặc vòng lặp gom kết quả nếu hợp đồng là **thử tất cả phần tử**, kể cả khi một số phần tử lỗi. Nhưng đừng thay `for...of await` bằng `Promise.allSettled` chỉ vì nhanh hơn; hai phiên bản có ý nghĩa khác nhau về thứ tự, phạm vi lỗi và số side effect đã chạy.

### 11.4. Bảng lựa chọn chiến lược bất đồng bộ

| Yêu cầu | Hướng phù hợp | Lưu ý |
| --- | --- | --- |
| Chỉ chọn một ứng viên rồi giữ hàng | `selectCandidate` + một lần `await reserve` | Không bắt đầu nhiều lệnh |
| Gửi nhiều thông báo phải đúng thứ tự | `for...of` + `await` | Dừng khi lỗi theo hợp đồng |
| Các tác vụ độc lập, cho phép song song | `Promise.all` với giới hạn concurrency nếu cần | Thứ tự hoàn tất không được bảo đảm |
| Thử tất cả và ghi nhận từng kết quả | `allSettled` hoặc vòng xử lý có kết quả riêng | Phân loại lỗi, tránh nuốt exception |
| Tìm ứng viên đầu tiên với phép kiểm tra async | `for...of` + `await predicate` | `Array.find` không chờ async predicate |
| Truy vấn async iterator/stream | `for await...of` và cơ chế đóng tài nguyên | Kiểm tra lifecycle của cursor |

Một `Array.find(async item => ...)` **không chờ** Promise của predicate; Promise là object truthy, nên kết quả có thể sai ngay tại phần tử đầu tiên. Với điều kiện async cần dừng sớm, dùng vòng `for...of` có `await` tường minh.

## 12. Dừng sớm trong luồng có side effect

Đôi khi “dừng ở phần tử đầu tiên” không đủ. Cần xác định **dừng trước hay sau khi tác dụng phụ xảy ra**.

Ví dụ tìm ứng viên có thể giữ hàng:

~~~typescript
async function tryReserveFirstAvailable(
  candidates: readonly OrderCandidate[],
  reserve: (orderId: string) => Promise<boolean>
): Promise<string | null> {
  for (const candidate of [...candidates].sort(compareCandidate)) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    const accepted = await reserve(candidate.id);
    if (accepted) {
      return candidate.id;
    }
  }
  return null;
}
~~~

**Hàm này có hợp đồng khác `reserveNextOrder`.** Nó có thể thử giữ hàng cho nhiều ứng viên cho tới khi một lần thành công. Điều này chỉ đúng nếu:

- `reserve` trả `false` khi **không thực hiện ghi** và cho phép thử ứng viên khác.
- Việc trả `false` không để lại reservation dở dang.
- Lỗi không được âm thầm chuyển thành `false` nếu trạng thái thực tế không biết.
- Retry hoặc gọi nhiều lần vẫn bảo vệ idempotency.
- Chính sách nghiệp vụ thực sự cho phép fallback.

Nếu `reserve` timeout sau khi database đã commit mà caller lại thử đơn tiếp theo, có nguy cơ **hai đơn đã được giữ hàng**. Vì vậy, đừng dùng `catch { continue; }` để “làm hệ thống chịu lỗi tốt hơn” khi một side effect có trạng thái kết quả không chắc chắn.

### 12.1. Dừng sớm và tính nguyên tử khác nhau

Dừng sớm giúp không **chủ ý** gọi side effect tiếp theo, nhưng không đảm bảo một side effect đã gọi thành công đúng một lần. Nếu nhiều worker chọn cùng một đơn hoặc retry sau timeout, cần unique constraint, lock hoặc idempotency key ở boundary thích hợp.

### 12.2. Query trước, command sau

Thiết kế `selectCandidate` tách khỏi `reserveNextOrder` còn giúp preview “đơn nào sẽ được chọn?” mà không vô tình giữ hàng. Đây là ứng dụng của nguyên tắc **Separate Query from Modifier**, nhưng không bắt buộc tạo CQRS hai database.

## 13. Mutation trong lúc duyệt: một lỗi khác về thứ tự

Một vòng lặp có thể thay đổi chính collection đang được duyệt:

~~~typescript
const values = [1, 2, 3, 4];

for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
  }
}

// Sau ví dụ này, có thể còn phần tử bị bỏ sót
// nếu các phần tử cần xóa đứng liền nhau.
~~~

Ví dụ rõ hơn:

~~~typescript
const statuses = ["DONE", "DONE", "PENDING"];

for (let i = 0; i < statuses.length; i++) {
  if (statuses[i] === "DONE") {
    statuses.splice(i, 1);
  }
}

// statuses còn ["DONE", "PENDING"], dù muốn bỏ hết "DONE".
~~~

Khi `splice` loại một phần tử, các phần tử sau dịch sang trái, trong khi `i` vẫn tăng. Kết quả: phần tử kế tiếp có thể bị bỏ qua.

### 13.1. Khi mục tiêu là tạo danh sách mới

~~~typescript
const statuses = ["DONE", "DONE", "PENDING"];
const pending = statuses.filter(status => status !== "DONE");

// pending = ["PENDING"]
// statuses không bị đổi.
~~~

Cách này phù hợp khi **được phép tạo mảng mới** và việc duyệt chỉ là lọc dữ liệu. Nó không tự thay thế logic có side effect “xóa một bản ghi database” hoặc “emit event cho từng mục bị bỏ”, vì các hành động đó có contract và lỗi riêng.

### 13.2. Khi bắt buộc thay collection tại chỗ

Có thể duyệt chỉ số từ cuối về đầu trong những trường hợp phù hợp, hoặc dùng cấu trúc dữ liệu/iterator API có hỗ trợ xóa an toàn. Nhưng phải nêu rõ:

- Caller có giữ cùng tham chiếu mảng và kỳ vọng nó bị mutate không?
- Thứ tự phần tử còn lại có cần giữ?
- Có observer/event phát khi xóa từng phần tử không?
- Nếu một bước lỗi giữa chừng, trạng thái còn lại có hợp lệ không?

Không có “một mẹo vòng lặp” áp cho mọi cấu trúc như Array, Map, Set, stream hoặc cursor database.

## 14. Iterator, stream và việc dừng sớm trước khi giải phóng tài nguyên

Với mảng trong bộ nhớ, `break` thường đơn giản. Với **database cursor, file stream, message subscription hoặc async iterator**, dừng sớm còn liên quan **vòng đời tài nguyên**.

Ví dụ ý tưởng:

~~~typescript
async function findFirstValidFromStream(
  stream: AsyncIterable<OrderCandidate>
): Promise<OrderCandidate | null> {
  for await (const candidate of stream) {
    if (candidate.status === "READY" &&
        hasValidLines(candidate.lines)) {
      return candidate;
    }
  }
  return null;
}
~~~

Khi `for await...of` dừng sớm, JavaScript thực hiện cơ chế đóng iterator thông qua `return()` nếu iterator có phương thức phù hợp. Nhưng việc **đóng kết nối database, giải phóng lock hoặc hủy subscription có đúng hay không** còn phụ thuộc implementation của nguồn.

Với những tài nguyên quan trọng, contract có thể cần `try/finally` và lệnh `close`/`release` tường minh:

~~~typescript
async function inspectWithCursor(
  cursor: {
    rows: AsyncIterable<OrderCandidate>;
    close(): Promise<void>;
  }
): Promise<OrderCandidate | null> {
  try {
    for await (const candidate of cursor.rows) {
      if (candidate.status === "READY" &&
          hasValidLines(candidate.lines)) {
        return candidate;
      }
    }
    return null;
  } finally {
    await cursor.close();
  }
}
~~~

Dạng trên cho biết ý định **luôn thử đóng cursor** khi thành công, kết thúc tự nhiên hoặc lỗi. Nếu `close` tự thất bại, việc nó che lỗi gốc hay được ghi nhận thế nào cần quy định theo thư viện/hệ thống. Không nên tự suy rằng mọi `break` luôn giải phóng mọi tài nguyên bên ngoài.

## 15. Vòng lặp xử lý sự kiện: phân biệt “đã xét” và “đã commit”

Giả sử worker đọc 100 message và gọi API cho mỗi message. Một biến đếm `processedCount++` bên trong vòng có thể được tăng:

- Trước khi gọi API.
- Sau khi API trả kết quả.
- Sau khi database commit.
- Sau khi message được ack.

Bốn vị trí mang ý nghĩa khác nhau. Một vòng lặp ngắn có thể gây lỗi báo cáo nếu **“processed” được hiểu là “đã commit”** nhưng code tăng count trước khi thành công.

Ví dụ:

~~~typescript
async function processBatch(
  messages: readonly Message[],
  handler: (message: Message) => Promise<void>
): Promise<number> {
  let completed = 0;

  for (const message of messages) {
    await handler(message);
    completed++;
  }

  return completed;
}
~~~

Trong ví dụ này, `completed` là số lời gọi `handler` đã **resolve** trước khi có lỗi. Nếu handler trả về thành công nhưng commit diễn ra bất đồng bộ ở nơi khác, `completed` vẫn không chắc là số message đã được commit. Hợp đồng với handler cần được định nghĩa.

### 15.1. Không dùng biến tích lũy chia sẻ khi chuyển sang parallel map

~~~typescript
let completed = 0;

await Promise.all(messages.map(async message => {
  await handler(message);
  completed++;
}));
~~~

Trong một JavaScript event loop, phép tăng biến đơn giản sau `await` thường không bị mất cập nhật do các callback chạy tuần tự từng đoạn, nhưng **thứ tự tăng và trạng thái khi một Promise reject** có thể khác. Khi `Promise.all` reject, các tác vụ khác có thể tiếp tục hoàn thành và tăng biến **sau khi caller đã bắt lỗi**. Do đó, không coi đây là phép biến đổi bảo toàn semantics từ vòng tuần tự.

Nếu cần kết quả từng message, thường nên thu kết quả có danh tính rõ (`fulfilled`/`rejected`) theo hợp đồng, thay vì phụ thuộc một biến global mutable và thứ tự hoàn tất.

### 15.2. “Exactly once” không đến từ vòng lặp

Nếu worker restart giữa xử lý và ack, message có thể được giao lại. Không có dạng `for` hay `reduce` nào tự bảo đảm tác dụng phụ chỉ diễn ra một lần. Cần idempotency, transaction/outbox, khóa duy nhất hoặc cơ chế tương ứng với hệ thống.

## 16. Kiểm thử thứ tự bằng dữ liệu cố ý không được sắp

Một test tốt **không** cho mảng đầu vào đã ở đúng thứ tự, vì implementation sai “chọn phần tử đầu tiên” vẫn có thể xanh.

~~~typescript
describe("selectCandidate", () => {
  const ready = (
    id: string,
    createdAtEpochMs: number
  ): OrderCandidate => ({
    id,
    createdAtEpochMs,
    status: "READY",
    lines: [{ sku: "SKU-1", quantity: 1 }]
  });

  it("selects the earliest ready order, not the first input", () => {
    const input = [
      ready("order-late", 300),
      ready("order-early", 100),
      ready("order-middle", 200)
    ];

    expect(selectCandidate(input)?.id).toBe("order-early");
  });

  it("uses ID to break equal-time ties", () => {
    const input = [
      ready("order-B", 100),
      ready("order-A", 100)
    ];

    expect(selectCandidate(input)?.id).toBe("order-A");
  });
});
~~~

Các test kiểm tra rõ thứ tự nghiệp vụ và tie-breaker, thay vì giả định database tự trả đúng thứ tự.

### 16.1. Test chứng minh mảng input không bị sort tại chỗ

~~~typescript
it("does not mutate caller array order", () => {
  const input: OrderCandidate[] = [
    {
      id: "later",
      createdAtEpochMs: 200,
      status: "READY",
      lines: [{ sku: "P-1", quantity: 1 }]
    },
    {
      id: "earlier",
      createdAtEpochMs: 100,
      status: "READY",
      lines: [{ sku: "P-2", quantity: 1 }]
    }
  ];

  const originalIds = input.map(order => order.id);

  expect(selectCandidate(input)?.id).toBe("earlier");
  expect(input.map(order => order.id)).toEqual(originalIds);
});
~~~

Chỉ kiểm tra các ID vẫn đúng thứ tự chứng minh **mảng không bị reorder** trong ví dụ. Nếu cần cam kết không thay object con, có thể freeze dữ liệu trong test hoặc chụp snapshot sâu, nhưng tránh giả định clone nông tự bảo vệ mọi nested field.

## 17. Kiểm thử dừng sớm và số lần thực thi

### 17.1. Dừng tại ứng viên hợp lệ đầu tiên

~~~typescript
it("skips invalid candidates and returns the first valid one", () => {
  const input: OrderCandidate[] = [
    {
      id: "blocked",
      createdAtEpochMs: 100,
      status: "BLOCKED",
      lines: [{ sku: "P-1", quantity: 1 }]
    },
    {
      id: "empty",
      createdAtEpochMs: 200,
      status: "READY",
      lines: []
    },
    {
      id: "eligible",
      createdAtEpochMs: 300,
      status: "READY",
      lines: [{ sku: "P-2", quantity: 2 }]
    },
    {
      id: "later",
      createdAtEpochMs: 400,
      status: "READY",
      lines: [{ sku: "P-3", quantity: 1 }]
    }
  ];

  expect(selectCandidate(input)?.id).toBe("eligible");
});
~~~

Với hàm thuần, kiểm tra giá trị được chọn là cần thiết; để xác nhận thật sự **không xét phần tử sau** trong một thuật toán có predicate đắt đỏ hoặc side effect, hãy thiết kế một test seam cho predicate hoặc một generator được kiểm soát. Không thêm spy vào implementation chỉ để đếm vòng lặp nếu hợp đồng bên ngoài không phụ thuộc chi tiết đó.

### 17.2. Test generator phát lỗi nếu đọc quá phần tử đầu

~~~typescript
function* stopSensitiveValues(): Generator<number> {
  yield 5;
  throw new Error("Read beyond first match");
}

function firstGreaterThanZero(values: Iterable<number>): number | null {
  for (const value of values) {
    if (value > 0) return value;
  }
  return null;
}

it("does not read later iterable elements after first match", () => {
  expect(firstGreaterThanZero(stopSensitiveValues())).toBe(5);
});
~~~

Test này chứng minh **dừng sớm có ý nghĩa quan sát được với lazy iterable**. Với mảng, predicate thuần có thể không tạo khác biệt trả về, nhưng với stream hoặc dữ liệu đắt đỏ, dừng sớm là một phần hợp đồng quan trọng.

### 17.3. Đừng coi số lần gọi callback luôn là hợp đồng

Ở một hàm tính tổng thuần, chỉ cần bảo vệ kết quả và tính đúng với dữ liệu biên; không nhất thiết khóa số lần reducer được gọi trừ khi hiệu năng/lifecycle là yêu cầu. Test quá gắn với implementation có thể cản refactoring hợp lệ. Chỉ kiểm tra số lần khi đó là **yêu cầu thật**, ví dụ reserve đúng một lần hoặc không gọi API sau khi tìm được kết quả.

## 18. Kiểm thử side effect và đường lỗi

### 18.1. Chỉ giữ hàng cho một đơn sau khi chọn

~~~typescript
describe("reserveNextOrder", () => {
  const ready = (
    id: string,
    createdAtEpochMs: number
  ): OrderCandidate => ({
    id,
    createdAtEpochMs,
    status: "READY",
    lines: [{ sku: "P-1", quantity: 1 }]
  });

  it("reserves only the highest-priority eligible order", async () => {
    const reserve = jest.fn().mockResolvedValue(undefined);

    await expect(reserveNextOrder(
      [ready("late", 300), ready("early", 100)],
      { reserve }
    )).resolves.toBe("early");

    expect(reserve).toHaveBeenCalledTimes(1);
    expect(reserve).toHaveBeenCalledWith("early");
  });

  it("does not reserve anything when no candidate exists", async () => {
    const reserve = jest.fn().mockResolvedValue(undefined);

    await expect(reserveNextOrder([], { reserve }))
      .resolves.toBeNull();
    expect(reserve).not.toHaveBeenCalled();
  });

  it("propagates a reservation failure without fallback", async () => {
    const reserve = jest.fn().mockRejectedValue(
      new Error("Inventory unavailable")
    );

    await expect(reserveNextOrder(
      [ready("first", 100), ready("second", 200)],
      { reserve }
    )).rejects.toThrow("Inventory unavailable");

    expect(reserve).toHaveBeenCalledTimes(1);
    expect(reserve).toHaveBeenCalledWith("first");
  });
});
~~~

Bộ test bảo vệ **hợp đồng của ví dụ**: một lần thử reserve, không fallback khi lỗi. Nếu hệ thống thật cần thử ứng viên kế tiếp sau một lỗi *được xác định là không ghi*, phải đổi hợp đồng và test. Không chuyển mọi exception thành lý do retry/fallback khi side effect có trạng thái không rõ.

### 18.2. Test empty versus no eligible

~~~typescript
it("returns null for nonempty list with no eligible order", () => {
  const input: OrderCandidate[] = [{
    id: "blocked",
    createdAtEpochMs: 100,
    status: "BLOCKED",
    lines: [{ sku: "P-1", quantity: 1 }]
  }];

  expect(selectCandidate(input)).toBeNull();
});
~~~

Theo hợp đồng hiện tại, cả danh sách rỗng và danh sách toàn đơn không đủ điều kiện đều trả `null`. Nếu caller cần phân biệt “không có dữ liệu” với “có dữ liệu nhưng bị chặn”, nên dùng **result type** có nhãn hoặc trả thêm thống kê, thay vì suy từ `null`.

### 18.3. Test dữ liệu rỗng ở cấp dòng hàng

~~~typescript
describe("hasValidLines", () => {
  it("rejects empty lines", () => {
    expect(hasValidLines([])).toBe(false);
  });

  it("requires positive safe integers", () => {
    expect(hasValidLines([
      { sku: "P-1", quantity: 2 },
      { sku: "P-2", quantity: 1 }
    ])).toBe(true);

    expect(hasValidLines([
      { sku: "P-1", quantity: 0 }
    ])).toBe(false);

    expect(hasValidLines([
      { sku: "P-1", quantity: Number.NaN }
    ])).toBe(false);
  });
});
~~~

Những test này làm rõ “rỗng là không hợp lệ” **trong trường hợp đơn phải có ít nhất một dòng**, không phải quy định mọi `every([])` phải trả false.

## 19. Kiểm thử bất đồng bộ với controlled promises

Đôi khi cần phân biệt:

- Hàm ngoài trả trước khi side effect hoàn tất.
- Các tác vụ được gọi đồng thời nhưng hoàn tất đảo thứ tự.
- Khi một tác vụ fail, những tác vụ khác có tiếp tục chạy không.

Dùng controlled Promise thay vì chờ ngẫu nhiên:

~~~typescript
function makeGate() {
  let open!: () => void;
  const wait = new Promise<void>(resolve => {
    open = resolve;
  });
  return { wait, open };
}

it("sequential loop waits before starting the next task", async () => {
  const first = makeGate();
  const calls: string[] = [];

  const notify = async (id: string): Promise<void> => {
    calls.push("start:" + id);
    if (id === "A") await first.wait;
    calls.push("done:" + id);
  };

  const running = notifyOrdersSequentially(["A", "B"], notify);
  expect(calls).toEqual(["start:A"]);

  first.open();
  await running;
  expect(calls).toEqual([
    "start:A", "done:A", "start:B", "done:B"
  ]);
});
~~~

Đoạn test chứng minh hợp đồng **tuần tự** của `for...of await`, không cần dùng `setTimeout` hay phụ thuộc tốc độ máy test.

### 19.1. Điều mà `Promise.all` bảo đảm và không bảo đảm

~~~typescript
const results = await Promise.all([
  Promise.resolve("first"),
  Promise.resolve("second")
]);
// results giữ thứ tự ["first", "second"].
~~~

Điều đó không nói thứ tự kết thúc của các tác vụ mạng. Khi side effect có ý nghĩa thứ tự như ghi transaction log, gửi email hoặc cập nhật cùng tài nguyên, chuyển sang `Promise.all` cần test riêng và có thể cần giới hạn concurrency.

### 19.2. Không dùng delay cố định để chứng minh thứ tự

Test kiểu “chờ 100 ms rồi assert” dễ flaky và không định nghĩa được tất cả lịch thực thi. Controlled promises/gates giúp tạo rõ các thứ tự xen kẽ quan trọng, nhưng cũng không thay thế kiểm thử concurrency của database/queue thật.

## 20. Khi nào vòng lặp có side effect là hợp lệ?

Vòng lặp dùng để thực hiện nhiều lệnh không tự xấu. Ví dụ worker xử lý từng item theo thứ tự, ghi trạng thái sau mỗi lần thành công:

~~~typescript
async function saveEachInOrder(
  items: readonly OrderCandidate[],
  save: (orderId: string) => Promise<void>
): Promise<void> {
  for (const item of items) {
    await save(item.id);
  }
}
~~~

Hàm này có **một trách nhiệm rõ ràng**: thực hiện lần lượt các lệnh lưu. Side effect là mục đích công khai, không phải tình cờ. Điều cần quy định thêm cho production:

- Nếu một item thất bại, dừng hay tiếp tục?
- Đã lưu các item trước thì có cần rollback không?
- Có retry và idempotency key không?
- Sự khác nhau giữa thứ tự input và thứ tự ưu tiên có quan trọng không?
- Có cần ghi kết quả lỗi theo từng item không?

**Giữ vòng lặp tường minh** đôi khi là lựa chọn dễ bảo trì nhất; không cần chuyển mọi vòng lặp thành chain `map/filter/reduce`.

## 21. Khi nào nên thay vòng lặp bằng pipeline?

Một pipeline có thể giúp khi mỗi bước **thuần, có tên và độc lập**:

~~~typescript
function eligibleOrderIds(
  candidates: readonly OrderCandidate[]
): string[] {
  return [...candidates]
    .filter(candidate =>
      candidate.status === "READY" &&
      hasValidLines(candidate.lines)
    )
    .sort(compareCandidate)
    .map(candidate => candidate.id);
}
~~~

Hàm này **thu thập mọi ID đủ điều kiện** theo thứ tự ưu tiên. Nó khác `selectCandidate` vì không dừng sau phần tử đầu và tạo array kết quả đầy đủ. Nếu caller cần danh sách để hiển thị, đó có thể là hợp đồng tốt. Nếu caller chỉ cần một đơn để giữ hàng, pipeline duyệt toàn bộ là chi phí thêm và có thể che yêu cầu dừng sớm.

### 21.1. Một pipeline đọc được khi dữ liệu và ý định rõ

- `filter`: loại phần tử không đủ điều kiện.
- `sort` trên bản sao: sắp xếp ưu tiên.
- `map`: lấy ID.

### 21.2. Pipeline khó hiểu khi có mutation lẫn trong callback

~~~typescript
const ids = candidates
  .filter(candidate => {
    audit(candidate.id); // Side effect.
    return candidate.status === "READY";
  })
  .map(candidate => {
    reserveImmediately(candidate.id); // Side effect có thể async.
    return candidate.id;
  });
~~~

Đây là thiết kế đáng nghi: query chọn ID bị trộn với audit/ghi giữ kho. Nếu `reserveImmediately` là async và không chờ, kết quả `ids` không cho biết reservation đã thành công hay chưa. Nên phân biệt bước tính toán với bước thực thi có contract rõ.

### 21.3. Performance và tính đọc hiểu phải được cân bằng

Nếu có hàng triệu phần tử, `[...candidates].sort` có chi phí bộ nhớ và thời gian. Có thể tìm ứng viên ưu tiên nhỏ nhất trong **một lượt duyệt O(n)** mà không sắp xếp toàn bộ, nếu không cần danh sách đã sort. Nhưng đổi thuật toán có thể ảnh hưởng cách xử lý hòa, kiểm tra phần tử lỗi và số lần gọi side effect; cần test ngữ nghĩa trước.

Một phiên bản thuần một lượt:

~~~typescript
function selectCandidateOnePass(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  let selected: OrderCandidate | null = null;

  for (const candidate of candidates) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    if (selected === null ||
        compareCandidate(candidate, selected) < 0) {
      selected = candidate;
    }
  }

  return selected;
}
~~~

Với input đã validate và comparator có thứ tự toàn phần như ví dụ, cách này chọn cùng ứng viên với bản sao + sort. Nhưng nó **phải duyệt hết** để tìm giá trị nhỏ nhất; không thể dừng ở phần tử đầu theo thứ tự input vì input chưa được bảo đảm đã sắp. Vậy **dừng sớm và tìm min trên dữ liệu chưa có thứ tự là hai yêu cầu khác nhau**.

## 22. Vòng lặp, stream và dữ liệu phân trang

Khi dữ liệu không nằm trọn trong một array, hợp đồng thứ tự cần được xử lý ở nguồn.

Giả sử SQL trả từng trang 100 đơn, nhưng mỗi trang chỉ sort theo `createdAtEpochMs` còn các bản ghi có cùng timestamp không có tie-breaker. Giữa các trang, đơn mới có thể được thêm, khiến kết quả bị lặp hoặc bỏ sót nếu phân trang theo offset.

Những câu hỏi cần xác minh:

- `ORDER BY` có gồm khóa tie-breaker ổn định không?
- Kết quả có dựa trên một snapshot database nhất quán không?
- Có cần keyset pagination hoặc cơ chế cursor được bảo đảm?
- Vòng lặp chỉ lấy trang đầu tiên rồi kết luận “không có ứng viên” dù các trang sau còn?
- Đường lỗi load trang có bị biến thành “hết dữ liệu”?
- Khi break sớm, cursor/transaction có được giải phóng?

Một `for...of` gọn không thể bù cho **hợp đồng dữ liệu đầu vào** bị thiếu. Khi thứ tự là nghĩa vụ nghiệp vụ, phải xác định nó từ persistence/query đến lúc chọn.

## 23. Liên hệ với các code smell trong module

| Code smell | Liên hệ với vòng lặp khó hiểu | Hướng điều tra |
| --- | --- | --- |
| **Long Method** | Một vòng vừa lọc, tính phí, giữ kho, gửi email và xử lý lỗi | Có nhiều bước thay đổi vì lý do khác nhau không? |
| **Large Class** | Một service sở hữu mọi batch loop, policy và giao dịch | Các trách nhiệm có thể tách theo use case/port không? |
| **Duplicate Code** | Nhiều worker sao chép cùng logic lọc/ưu tiên/empty handling | Có cùng chính sách thật sự không, hay khác phiên bản/luồng? |
| **Feature Envy** | Vòng lặp đọc sâu trạng thái của order để quyết định thay object/domain policy | Ai sở hữu bất biến và eligibility? |
| **Shotgun Surgery** | Một quy tắc chọn đơn đổi làm nhiều loop rải rác phải sửa | Có một nguồn policy chung cần được tập trung không? |
| **Mutable Data** | Vòng lặp thay mảng đang duyệt hoặc cập nhật biến chia sẻ trong callback | Có rò alias, sai scope, interleaving không? |
| **Repeated Conditionals** | Nhiều loop lặp cùng `if (status...)` | Cùng tri thức nghiệp vụ hay chỉ cùng discriminator? |

### 23.1. Vòng lặp dài không tự là Long Method

Một thuật toán có nhiều bước và biến nhưng **chỉ một trách nhiệm**, được kiểm thử rõ, có thể hợp lý. Dấu hiệu mạnh hơn là vòng lặp vừa chọn đơn vừa thay đổi nhiều hệ thống ngoài theo những lý do thay đổi không cùng nhau.

### 23.2. Đừng tập trung mọi logic vào một class chỉ để hết trùng

Nếu mỗi worker có rule khác nhau về thứ tự ưu tiên, một `GeneralBatchProcessor` với hàng chục flag có thể là **abstraction sai**. Nếu nhiều worker thực sự dùng **cùng một policy chọn đơn**, chia sẻ hàm thuần `selectCandidate` có thể giảm Duplicate Code và Shotgun Surgery.

### 23.3. Lỗi liên quan dữ liệu mutable đôi khi nằm bên ngoài vòng

Vòng duyệt có thể đúng nhưng input được một thành phần khác mutate đồng thời; hoặc record thiếu field từ API gây hành vi khác. Cần theo dữ liệu từ nguồn, không quy mọi lỗi cho cú pháp `for`.

## 24. Phiếu chẩn đoán theo ticket thực tế

Giả sử ticket:

> “Worker phải ưu tiên đơn `READY` cũ nhất, không giữ hàng cho hai đơn trong cùng một lần chạy. Khi không có ứng viên, trả trạng thái không có việc, không ném lỗi. Sau một timeout ở inventory, không được lặng lẽ thử đơn khác vì chưa biết lần giữ hàng trước đã thành công hay chưa.”

Bảng bằng chứng:

| Trường | Cần kiểm chứng |
| --- | --- |
| Nguồn dữ liệu | Query lấy candidates, thứ tự, phân trang, snapshot |
| Điều kiện hợp lệ | Status READY, có dòng hàng, quantity dương |
| Thứ tự | `createdAtEpochMs` tăng, tie-breaker ID |
| Dừng sớm | Sau khi đã chọn một ứng viên |
| Side effect | Một lần `reserve(selected.id)` |
| Rỗng | `null`, không gọi `reserve` |
| Lỗi | Timeout từ reserve phải được báo; không fallback tự động |
| Đồng thời | Unique reservation/idempotency khi nhiều worker cùng chọn |
| Hành vi cũ cần bảo vệ | Những rule hợp lệ, kết quả/chữ ký đang dùng |
| Test | Unsorted input, tie, empty, invalid line, reserve once, failure |
| Chỉ số hỗ trợ | Lỗi giữ trùng, số request inventory, thời gian xử lý |
| Refactoring | Hàm chọn thuần + command rõ ràng; không đổi transaction ngoài yêu cầu |

Một kết luận có căn cứ:

> “Vòng lặp hiện tại sắp mảng tại chỗ, dùng `forEach(async)` nên không chờ và không dừng sau lần reserve đầu. Điều đó có thể làm thay dữ liệu của caller, trả kết quả sớm và giữ nhiều đơn. Tách bước chọn ứng viên có thứ tự xác định khỏi một lệnh reserve; bổ sung test cho rỗng, tie, dừng sớm và lỗi timeout. Việc chống trùng giữa worker cần được xác nhận ở persistence.”

Kết luận như vậy cụ thể hơn “forEach không tốt, thay bằng reduce”.

## 25. Quy trình refactoring an toàn

### Bước 1 — Ghi hợp đồng trước khi đổi vòng

Xác định mục đích: tìm một ứng viên, liệt kê mọi ứng viên, tổng hợp, cập nhật toàn bộ hay dừng khi có lỗi. Ghi bốn câu hỏi **thứ tự, dừng sớm, side effect, dữ liệu rỗng**.

### Bước 2 — Lần theo dữ liệu và caller

Xác minh thứ tự từ database, khả năng có record thiếu, dữ liệu có thể bị mutate và ai đang sử dụng output. Nếu có API/queue bên ngoài, xác minh các phiên bản và yêu cầu lịch sử.

### Bước 3 — Viết characterization tests

Chọn input cố ý **không có thứ tự**, có tie, có phần tử bị bỏ qua, empty, invalid, lỗi ở đầu/cuối và side effect có controlled Promise. Nếu code cũ có bug, ghi đó là bug cần sửa với acceptance criteria rõ.

### Bước 4 — Tách điều kiện thuần trước

Đặt eligibility/comparator vào hàm nhỏ có tên. Giữ side effect ở bước rõ nghĩa. Không đổi cách xử lý timeout hoặc thứ tự commit chỉ vì muốn “giảm số dòng”.

### Bước 5 — Chọn cấu trúc điều khiển đúng

- `find` nếu đã có thứ tự và cần phần tử đầu tiên với predicate đồng bộ.
- `some`/`every` cho kiểm tra tồn tại/tất cả, kèm hợp đồng empty.
- `for...of` nếu cần `break`/`continue`, async tuần tự hoặc side effect rõ.
- `filter/map` cho tạo collection mới từ dữ liệu thuần.
- `reduce` cho tích lũy có identity rõ.
- Một lượt quét min/max nếu cần tối ưu mà không phải sắp toàn bộ.

### Bước 6 — Kiểm tra side effect và concurrency

Không tự chuyển từ tuần tự sang `Promise.all` nếu thứ tự quan trọng. Không nuốt lỗi ghi; xác định idempotency, transaction và cleanup của tài nguyên.

### Bước 7 — Đọc diff và xác minh lại hợp đồng

Kiểm tra kết quả trên empty/no-match, số lần gọi port, thứ tự, exception, mutation đầu vào và dữ liệu lịch sử. Các test ở tầng adapter/DB phải xác minh thứ unit test không thể nhìn thấy.

### Bước 8 — Đánh giá mức cải thiện

Mục tiêu không phải giảm số vòng lặp hoặc loại chữ `for`, mà là **dễ hiểu hơn phần tử nào được chọn, khi nào thoát và side effect nào được phép xảy ra**.

## 26. Những sai lầm thường gặp

### Sai lầm 1 — Thay vòng lặp bằng chain cho ngắn mà đổi điểm dừng

`find` dừng sớm, `filter` duyệt hết; `reduce` không có `break` thông thường. Hãy kiểm tra số lần predicate được chạy khi có side effect hoặc nguồn lazy.

### Sai lầm 2 — Dùng `forEach(async)` rồi tưởng đã chờ

`forEach` bỏ qua Promise của callback. Chọn `for...of await` hoặc một chiến lược Promise có hợp đồng đồng thời rõ.

### Sai lầm 3 — Sắp xếp tại chỗ một collection caller còn dùng

`sort` đổi mảng gốc. Sao chép trước khi sort nếu cần giữ input và kiểm tra object con không bị mutate.

### Sai lầm 4 — Không quy định tie-breaker

Hai record có cùng ưu tiên nhưng nguồn dữ liệu trả thứ tự khác nhau có thể dẫn tới lựa chọn khác nhau. Xác định cách hòa theo hợp đồng.

### Sai lầm 5 — Chỉ dùng `every` để bảo đảm danh sách có phần tử

`every([])` là `true`. Nếu yêu cầu ít nhất một dòng, kiểm tra `length > 0` riêng.

### Sai lầm 6 — Dùng `reduce` không giá trị khởi tạo trên mảng có thể rỗng

Nó ném `TypeError`. Chỉ thêm initial value khi có identity hợp lệ theo nghiệp vụ; không đặt 0 làm mặc định cho mọi phép min/max.

### Sai lầm 7 — Coi lỗi tải dữ liệu như danh sách rỗng

Trả `[]` khi API timeout có thể làm worker báo “không có việc” sai. Phân biệt không có record với đọc dữ liệu thất bại.

### Sai lầm 8 — Thay input trong lúc duyệt rồi bỏ sót phần tử

`splice` khiến chỉ số và phần tử dịch chuyển. Chọn lọc dữ liệu mới hoặc cách xóa tại chỗ được kiểm chứng.

### Sai lầm 9 — Chuyển vòng tuần tự sang `Promise.all` vì nhanh hơn

Tác dụng phụ hoàn tất không đúng thứ tự; khi một Promise lỗi, các tác vụ khác có thể còn chạy. Không coi đó là refactoring bảo toàn hành vi.

### Sai lầm 10 — Nuốt lỗi side effect rồi thử phần tử tiếp

Timeout sau commit có thể không phải lỗi “chưa ghi”. Nếu fallback vô điều kiện, có thể giữ hàng cho hai đơn. Cần kết quả có phân loại và idempotency.

### Sai lầm 11 — Cho rằng dừng sớm đã giải quyết concurrency

Hai worker độc lập vẫn có thể chọn cùng đơn. Dùng atomic reservation/lock/idempotency ở boundary có quyền ghi.

### Sai lầm 12 — Quên đóng stream/cursor

Dừng sớm có thể ảnh hưởng lifecycle. Kiểm tra iterator cleanup và dùng `finally` khi nguồn yêu cầu.

### Sai lầm 13 — Chỉ test input đã sắp đúng

Implementation chọn phần tử đầu tiên theo input sẽ xanh, dù không áp chính sách ưu tiên. Test phải cố ý đảo thứ tự và thêm trường hợp hòa.

### Sai lầm 14 — Tạo helper chung cho các vòng có chính sách khác nhau

Hai vòng giống cú pháp có thể thuộc hai luồng với nghĩa dừng, retry và rỗng khác nhau. Không gộp chỉ để giảm Duplicate Code nhìn thấy.

## 27. Bài tập thực hành

### Bài A — Thứ tự không được cam kết

Worker lấy danh sách từ SQL không có `ORDER BY` rồi dùng `find(order => order.status === "READY")`. Yêu cầu: chọn đơn cũ nhất.

**Gợi ý:** `find` chỉ chọn phần tử đầu theo thứ tự nhận. Phải định nghĩa thứ tự ưu tiên ở query hoặc comparator; tie-breaker nếu cần, test với input đảo thứ tự.

### Bài B — Dùng `forEach` như `break`

~~~typescript
let first: number | null = null;
[2, 4, 6].forEach(x => {
  if (x > 0) {
    first = x;
    return;
  }
});
~~~

**Gợi ý:** Kết quả `first` là 6, vì callback `return` không dừng `forEach`. Chọn `find` hoặc vòng tường minh.

### Bài C — Tìm kiếm async bằng `find`

~~~typescript
const first = orders.find(async order => {
  return await inventory.isAvailable(order.id);
});
~~~

**Gợi ý:** `find` không đợi async predicate; Promise trả về là truthy. Với yêu cầu tìm đầu tiên theo thứ tự có kiểm tra async, dùng `for...of` với `await`.

### Bài D — Dữ liệu rỗng trong kiểm tra số lượng

~~~typescript
const valid = lines.every(line => line.quantity > 0);
~~~

Với `lines = []`, `valid` bằng bao nhiêu? Nếu đơn phải có ít nhất một dòng, sửa thế nào?

**Gợi ý:** `true`; thêm `lines.length > 0` và kiểm tra số nguyên dương.

### Bài E — Reduce không có initial

~~~typescript
const amounts: number[] = [];
const total = amounts.reduce((a, b) => a + b);
~~~

**Gợi ý:** Ném `TypeError`. Nếu tổng của danh sách rỗng được định nghĩa là 0, dùng initial 0. Với nghiệp vụ yêu cầu ít nhất một khoản, chủ động báo lỗi đầu vào.

### Bài F — Tác dụng phụ trước khi break

Vòng lặp gọi `reserve(order.id)` cho mỗi đơn rồi mới kiểm tra nếu đơn phù hợp thì `break`.

**Gợi ý:** Có thể giữ hàng cho những đơn không được chọn. Kiểm tra eligibility trước side effect, tách chọn thuần và lệnh ghi nếu hợp đồng yêu cầu reserve đúng một lần.

### Bài G — Promise.all và thứ tự

Có ba email cần gửi theo thứ tự A → B → C vì email sau phụ thuộc vào email trước. Người viết đổi `for...of await` sang `Promise.all`.

**Gợi ý:** Không bảo toàn thứ tự hoàn tất/tác dụng phụ. Giữ tuần tự hoặc thiết kế phụ thuộc rõ.

### Bài H — Mutate mảng khi duyệt

Một vòng `for (let i = 0; i < xs.length; i++)` dùng `splice(i, 1)` xóa phần tử khớp; các phần tử khớp đứng liền nhau.

**Gợi ý:** Phần tử mới dịch vào vị trí `i` có thể bị bỏ qua. Dùng `filter` nếu tạo mảng mới được phép, hoặc kỹ thuật mutate tại chỗ có kiểm chứng.

### Bài I — Side effect bị timeout

`reserve(first.id)` timeout sau khi gửi request. Code `catch` rồi thử `reserve(second.id)`.

**Gợi ý:** Có thể request đầu đã commit. Không fallback nếu chưa biết trạng thái; cần idempotency/reconciliation và hợp đồng lỗi rõ.

### Bài J — Đếm số item đã xử lý

Loop tăng `processed++` trước khi gọi handler. Handler lỗi ở item thứ ba.

**Gợi ý:** `processed` có thể đang đếm **đã thử** chứ không phải **đã hoàn thành**. Đặt biến và điểm tăng theo ý nghĩa nghiệp vụ, test lỗi giữa chừng.

### Bài K — Dừng sớm làm bỏ qua kiểm tra dữ liệu

Một batch bắt buộc mọi record đúng schema; code dùng `find` tìm record phù hợp rồi không duyệt phần còn lại.

**Gợi ý:** Hợp đồng đòi kiểm tra toàn bộ trước khi ghi, nên cần bước validation batch tách khỏi selection. Dừng sớm chỉ đúng nếu cho phép bỏ qua các record chưa xét.

### Bài L — Nguồn dữ liệu dài và bộ nhớ

Có một triệu đơn, code copy và sort toàn bộ chỉ để chọn đơn đủ điều kiện cũ nhất.

**Gợi ý:** Có thể dùng SQL `ORDER BY`/index theo hợp đồng hoặc một lượt quét chọn min với tie-breaker. Nhưng phải xét phân trang, độ nhất quán và lỗi đầu vào trước khi thay thuật toán.

## 28. Checklist trước khi kết luận refactoring hoàn tất

- [ ] Tôi biết **mục đích chính của vòng**: tìm một, lọc tất cả, tích lũy hay thực thi nhiều lệnh.
- [ ] Tôi xác định **thứ tự đầu vào có được cam kết hay không**.
- [ ] Tôi đã định nghĩa thứ tự ưu tiên và cách xử lý **tie** khi cần.
- [ ] Tôi phân biệt **thứ tự bắt đầu** và **thứ tự hoàn tất** của tác vụ async.
- [ ] Tôi hiểu chính xác nơi `break`, `continue` và `return` tác động.
- [ ] Tôi không dùng `forEach(async)` để mong chờ hoặc dừng sớm.
- [ ] Tôi không dùng `find(async ...)` như một async search hợp lệ.
- [ ] Tôi kiểm tra `some([])`, `every([])`, `find([])` và `reduce([])` theo nghĩa nghiệp vụ.
- [ ] Tôi không âm thầm đồng nhất **không có dữ liệu** với **lỗi tải dữ liệu**.
- [ ] Tôi kiểm tra input có thể bị `sort` hoặc thao tác trên object con làm thay đổi không.
- [ ] Tôi biết **side effect nào được phép xảy ra** trước và sau điểm dừng.
- [ ] Tôi bảo vệ giao dịch/idempotency khi có retry và worker đồng thời.
- [ ] Tôi biết đường lỗi có được phép **fallback sang phần tử khác** hay không.
- [ ] Tôi kiểm tra lifecycle của stream/cursor nếu dừng sớm.
- [ ] Test có input **không đúng thứ tự**, tie, no-match, empty và invalid data.
- [ ] Test đo đúng **số lần gọi port ghi** khi đó là hợp đồng.
- [ ] Tôi không đổi tuần tự thành đồng thời nếu chưa được chấp nhận về hành vi.
- [ ] Tôi không tạo pipeline dài chứa side effect ẩn chỉ để giảm chữ `for`.
- [ ] Nếu cần tối ưu, tôi đã giữ nguyên hợp đồng về lựa chọn, lỗi và input mutation.
- [ ] Tôi đã đọc caller, test và lịch sử thay đổi trước khi gộp các vòng giống nhau.
- [ ] Kết quả được đánh giá bằng **khả năng suy luận, tính đúng và chi phí bảo trì**, không chỉ số dòng giảm.

## 29. Tổng kết

**Một vòng lặp khó hiểu thường che giấu bốn hợp đồng: thứ tự, điểm dừng, tác dụng phụ và cách xử lý dữ liệu rỗng.** Chỉ cần bỏ sót một hợp đồng, chuyển từ `for...of` sang `find`, `filter`, `reduce`, `forEach` hoặc `Promise.all` có thể làm phần mềm chọn sai phần tử, bỏ qua dữ liệu, trả kết quả quá sớm hoặc thực hiện thêm lệnh ghi.

Trong ví dụ chọn đơn, giải pháp có căn cứ là **xác định thứ tự ưu tiên, tách eligibility thành quyết định thuần, xử lý empty rõ ràng và chỉ gọi reserve ở bước command**. Nhưng với batch validation, stream, xử lý song song hoặc fallback sau lỗi, chính sách có thể khác và cần test riêng. Hãy refactor dựa trên **luồng sử dụng, hợp đồng nghiệp vụ, dữ liệu thật và bằng chứng kiểm thử**, thay vì mặc định cú pháp ngắn hơn thì thiết kế tốt hơn.
