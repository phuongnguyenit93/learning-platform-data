# Giữ vòng lặp tường minh khi điều khiển luồng hoặc hiệu năng cần thiết

> **Chương:** Vòng lặp khó hiểu  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng bằng ngữ cảnh, test và chỉ số để chọn refactoring phù hợp thay vì sửa máy móc.

Không phải mọi vòng lặp `for`, `while` hay `for await...of` đều là code smell. Có lúc một vòng lặp dài, nhiều biến đếm và điều kiện lồng nhau thực sự che mất ý định. Nhưng cũng có những trường hợp **vòng lặp tường minh là cách diễn đạt tốt nhất**: cần `break` khi đủ kết quả, `continue` để bỏ bản ghi, `return` khi tìm thấy giá trị, xử lý từng tác dụng phụ theo thứ tự, đóng tài nguyên khi dừng sớm hoặc tránh tạo các mảng trung gian lớn.

Nếu thấy một vòng lặp rồi lập tức thay bằng `map`, `filter` và `reduce` để code “functional” hơn, ta có thể **làm mất tính dừng sớm, đổi thứ tự bất đồng bộ, tính toán thừa hoặc che đi quy tắc lỗi**. Ngược lại, giữ một vòng `while` có nhiều cờ dừng, nhiều chỉ số và cập nhật trạng thái ở nhiều nhánh cũng không phải lựa chọn tốt chỉ vì nó nhanh.

Bài học này hướng dẫn một quyết định thiết kế chính xác: **giữ vòng lặp tường minh khi chính điều khiển luồng hoặc ràng buộc hiệu năng là một phần của ý định nghiệp vụ/kỹ thuật; đơn giản hóa hình thức vòng lặp và kiểm thử hành vi thay vì ép chuyển sang một style cố định**.

Sau bài học, bạn có thể:

- Phân biệt vòng lặp khó hiểu do **trách nhiệm trộn lẫn** với vòng lặp tường minh cần thiết để kiểm soát `break`, `continue`, `await`, retry và tài nguyên.
- Xác định hợp đồng vòng lặp: thứ tự đầu vào, điều kiện dừng, kết quả, số bản ghi đã đọc, tác dụng phụ và ngoại lệ.
- Quyết định khi nào dùng `map`, `filter`, `reduce`, `find`, `some`, iterator hoặc vòng lặp tường minh.
- Refactor một vòng lặp có nhiều cờ dừng thành vòng `for...of` có guard clause và điều kiện rõ mà **không bỏ tính dừng sớm**.
- Viết test **bản ghi có được đọc hay không**, iterator có được đóng không và luồng bất đồng bộ có đúng thứ tự không.
- Đánh giá thời gian chạy, bộ nhớ, khả năng đọc hiểu và chi phí abstraction trước khi kết luận refactoring có lợi.

## 1. “Vòng lặp khó hiểu” không đồng nghĩa “có từ khóa for”

**Confusing Loops** là một dấu hiệu thiết kế khi việc lặp khiến người đọc khó xác định **vòng lặp đang làm gì, khi nào dừng và trạng thái nào được sửa**. Nguyên nhân có thể là nhiều trách nhiệm, điều kiện dừng rải rác, biến tạm bị cập nhật ở các nhánh hoặc tác dụng phụ bị trộn với phép tính.

Những dấu hiệu cần điều tra:

| Dấu hiệu | Câu hỏi cần hỏi | Hướng cải thiện khả dĩ |
| --- | --- | --- |
| `while` dùng nhiều cờ `done`, `found`, `stop` | Cờ nào thật sự quyết định dừng? | `break`, `return` hoặc guard clause |
| Nhiều tầng `if` trong một vòng | Có thể bỏ qua trường hợp sớm? | `continue` với điều kiện rõ |
| Vòng lặp vừa validate, gọi DB, ghi event và tính toán | Có đang trộn các trách nhiệm/side effect? | Extract Function, ranh giới transaction rõ |
| Nhiều chỉ số cùng tăng/giảm | Đang duy trì invariant nào? | Đặt tên biến, kiểm tra biên, tách thuật toán |
| `filter(...).map(...).reduce(...)` nối dài | Có phân bổ dữ liệu trung gian lớn hoặc mất điều kiện dừng? | Gộp một lượt nếu đo đạc cho thấy cần |
| `forEach(async ...)` | Caller có đang chờ mọi thao tác không? | `for...of` + `await` hoặc concurrency giới hạn có chủ đích |
| Một vòng `for` ngắn, rõ, có `break` | Điều kiện dừng có ý nghĩa không? | **Có thể giữ nguyên** |
| Vòng lặp trong thuật toán tối ưu | Có invariant/độ phức tạp không hiển nhiên? | Giữ cấu trúc nếu tốt, thêm test/comment lý do |

**Điều cần loại bỏ là sự khó hiểu**, không phải bản thân cú pháp lặp. Một `for` 12 dòng có thể rõ hơn pipeline 4 dòng nhưng dùng callback lồng nhau, biến mutable bên ngoài và khó thấy nơi dừng.

### Vòng lặp tường minh có thể nêu rõ mục đích

```ts
for (const record of records) {
  if (!record.isRelevant) continue;
  if (record.timestampMs < cutoffMs) break;
  process(record);
}
```

Đoạn trên chỉ đúng khi **records được sắp từ mới đến cũ** và `process` có hợp đồng phù hợp. Trong ngữ cảnh này, `continue` là bỏ bản ghi, còn `break` là dừng đọc phần còn lại vì mọi bản ghi sau đều cũ hơn. Nếu không có bảo đảm thứ tự, `break` là bug. Như vậy, khả năng hiểu vòng lặp không thể tách khỏi **hợp đồng của nguồn dữ liệu**.

## 2. Quyết định theo mục đích: biến đổi hay điều khiển luồng?

Một số thao tác cần duyệt toàn bộ dữ liệu theo cùng quy tắc; chúng thường rất hợp với các combinator như `map` và `filter`. Những thao tác khác phải **dừng sớm, giữ thứ tự side effect hoặc quản lý tài nguyên**; vòng lặp có điều kiện tường minh có thể phù hợp hơn.

| Nhu cầu | Công cụ thường rõ | Điểm phải kiểm chứng |
| --- | --- | --- |
| Biến đổi **mọi** phần tử độc lập | `map` | Callback thuần hay có side effect? |
| Lọc **toàn bộ** mảng | `filter` | Có cần xử lý tất cả phần tử không? |
| Gộp toàn bộ thành một giá trị | `reduce` hoặc `for...of` | Công thức, thứ tự và kết quả khi rỗng |
| Tìm phần tử đầu thỏa điều kiện | `find` | Có dừng ngay khi tìm thấy không? |
| Kiểm tra có phần tử nào thỏa | `some` | Callback có được dừng sớm không? |
| Quét đến một **ngưỡng thời gian đã sắp xếp** | `for...of` với `break`; hoặc iterator lấy prefix | Không đọc các phần tử sau ngưỡng |
| Bỏ bản ghi không hợp lệ, dừng khi đủ `limit` | `for...of` + `continue`/`break` | Kết quả và số lần đọc |
| Gửi thao tác bất đồng bộ **lần lượt** | `for...of` + `await` hoặc `for await...of` | Thứ tự, lỗi và cleanup |
| Gửi thao tác độc lập **song song có giới hạn** | Concurrency pool/queue được kiểm soát | Giới hạn tải, thứ tự kết quả, retry |
| Retry theo số lần và loại lỗi | `for`/`while` rõ điều kiện dừng | Idempotency, delay, cancellation |
| Duyệt dữ liệu rất lớn/stream | Iterator/async iterator, vòng lặp một lượt | Bộ nhớ, đóng nguồn và backpressure |

`map` không “xấu”, `for` cũng không “tốt” ở mọi tình huống. Với **mảng nhỏ, logic thuần và nhu cầu xem tất cả phần tử**, pipeline có thể ngắn và dễ hiểu hơn. Với **stream, mảng lớn, điều kiện dừng sớm hoặc side effect có thứ tự**, một vòng lặp tường minh thường dễ bảo vệ hợp đồng hơn.

### Câu hỏi trước khi chọn hình thức

1. Có thực sự cần **duyệt hết đầu vào** không?
2. Phần tử nào bị bỏ qua, phần tử nào khiến ta **dừng hoàn toàn**?
3. Nguồn có bảo đảm **thứ tự** hoặc tính nhất quán của snapshot không?
4. Callback có I/O, mutation, lỗi hoặc `await` không?
5. Khi dừng sớm, iterator, cursor hay stream có cần **đóng** không?
6. Kết quả có thể được tạo dần hay cần giữ cả một mảng trung gian?
7. Hạn chế hiệu năng đã được **đo** hay chỉ là dự đoán?
8. Người bảo trì có nhìn ngay ra điều kiện dừng và invariant không?

## 3. Ca nghiên cứu: quét giao dịch đến khi đủ kết quả hoặc quá thời hạn

Giả sử ứng dụng giám sát phải lấy **tối đa N giao dịch có giá trị cao** trong một khoảng thời gian gần đây. Dữ liệu đầu vào đã được repository **sắp theo thời điểm giảm dần** (mới nhất trước). Mỗi giao dịch có mã, thời điểm Unix milliseconds, trạng thái và số tiền theo cents của một đơn vị tiền đã thống nhất.

Quy tắc minh họa:

- Chỉ chọn giao dịch có `status = "POSTED"`.
- Chỉ chọn số tiền `amountCents >= minAmountCents`.
- Chỉ lấy giao dịch có `occurredAtMs >= cutoffInclusiveMs`, **bao gồm đúng mốc cutoff**.
- Giữ thứ tự mới đến cũ trong kết quả.
- Khi gặp phần tử **cũ hơn cutoff**, dừng vì các phần tử sau cũng cũ hơn.
- Khi đủ `limit` kết quả, dừng và **không đọc thêm** dữ liệu nguồn.
- `limit = 0` trả mảng rỗng, không bắt đầu duyệt.
- Các tùy chọn phải là số nguyên an toàn, không âm.

Đây là **ví dụ quét dữ liệu**, không phải một hệ thống phát hiện gian lận thật. Nguồn dữ liệu được giả định có trạng thái/thời điểm/số tiền đã validate và bảo đảm **sắp xếp giảm dần**. Nếu nguồn không tuân thủ, dùng `break` theo cutoff có thể bỏ sót dữ liệu; cần kiểm tra upstream hoặc dùng thuật toán khác.

### 3.1. Mô hình dữ liệu và validation chung

```ts
type TransactionStatus = "PENDING" | "POSTED" | "REVERSED";

type Transaction = Readonly<{
  id: string;
  occurredAtMs: number;
  status: TransactionStatus;
  amountCents: number;
}>;

type SelectedTransaction = Readonly<{
  id: string;
  occurredAtMs: number;
  amountCents: number;
}>;

type ScanOptions = Readonly<{
  cutoffInclusiveMs: number;
  minAmountCents: number;
  limit: number;
}>;

function validateScanOptions(options: ScanOptions): void {
  if (!Number.isSafeInteger(options.cutoffInclusiveMs)
      || options.cutoffInclusiveMs < 0) {
    throw new Error("Invalid cutoff");
  }
  if (!Number.isSafeInteger(options.minAmountCents)
      || options.minAmountCents < 0) {
    throw new Error("Invalid minimum amount");
  }
  if (!Number.isSafeInteger(options.limit)
      || options.limit < 0) {
    throw new Error("Invalid result limit");
  }
}
```

Tách validation ra khỏi luồng duyệt để thấy **hợp đồng của tùy chọn**. Ta không kiểm tra từng giao dịch trong vòng lặp vì repository được giả định cung cấp bản ghi hợp lệ; nếu dữ liệu đến từ nơi không tin cậy, cần một lớp validation hoặc chiến lược xử lý bản ghi lỗi có test riêng.

### 3.2. Trước refactoring: cờ dừng và điều kiện lồng nhau

```ts
function findHighValueBefore(
  transactions: ReadonlyArray<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);

  const selected: SelectedTransaction[] = [];
  let index = 0;
  let shouldStop = options.limit === 0;

  while (index < transactions.length && !shouldStop) {
    const tx = transactions[index];
    index += 1;

    if (tx.occurredAtMs < options.cutoffInclusiveMs) {
      shouldStop = true;
    } else {
      if (tx.status === "POSTED") {
        if (tx.amountCents >= options.minAmountCents) {
          selected.push({
            id: tx.id,
            occurredAtMs: tx.occurredAtMs,
            amountCents: tx.amountCents
          });

          if (selected.length >= options.limit) {
            shouldStop = true;
          }
        }
      }
    }
  }

  return selected;
}
```

Hàm này có thể cho kết quả đúng theo hợp đồng, nhưng điều kiện **bỏ qua**, **thu thập**, **dừng theo cutoff** và **dừng theo limit** đều nằm trong cấu trúc lồng nhau, cùng một cờ `shouldStop`. Khi thêm trạng thái `REVERSED` hoặc một điều kiện lọc mới, người sửa phải quan sát kỹ từng nhánh.

Giữ vòng lặp **không có nghĩa giữ nguyên hình dạng khó hiểu**. Ta có thể làm rõ điều kiện mà vẫn giữ khả năng dừng sớm.

### 3.3. Sau refactoring: vòng `for...of` tường minh, mỗi điều kiện một ý nghĩa

```ts
function findHighValueTransactions(
  source: Iterable<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);
  if (options.limit === 0) return [];

  const selected: SelectedTransaction[] = [];

  for (const tx of source) {
    // Nguồn đã được sắp mới -> cũ: phần sau cũng nằm ngoài cutoff.
    if (tx.occurredAtMs < options.cutoffInclusiveMs) break;

    // Bản ghi không đủ điều kiện không làm kết thúc việc quét.
    if (tx.status !== "POSTED") continue;
    if (tx.amountCents < options.minAmountCents) continue;

    selected.push({
      id: tx.id,
      occurredAtMs: tx.occurredAtMs,
      amountCents: tx.amountCents
    });

    // Đã đủ kết quả: không cần đọc các phần tử tiếp theo.
    if (selected.length === options.limit) break;
  }

  return selected;
}
```

**Đây là một phiên bản thay thế**, không yêu cầu gọi cả hai hàm trong production. Bản mới nhận `Iterable<Transaction>` thay vì chỉ `ReadonlyArray<Transaction>`, nhờ đó có thể sử dụng iterator/generator đồng bộ mà không nhất thiết materialize toàn bộ. Với đầu vào là mảng đã sắp xếp, kết quả dự kiến giống bản trước; mở rộng loại nguồn là thay đổi API có chủ đích cần kiểm chứng riêng nếu công khai.

### 3.4. Vì sao vòng lặp này nên giữ tường minh?

| Câu lệnh | Ý nghĩa | Vì sao không nên che |
| --- | --- | --- |
| `if (limit === 0) return []` | Không cần đọc nguồn | Nguồn có thể mở cursor/đọc đắt |
| `if (occurredAtMs < cutoff) break` | Đã vượt vùng dữ liệu cần quét | Phụ thuộc bảo đảm **sắp xếp giảm dần** |
| `if (status !== "POSTED") continue` | Bỏ giao dịch chưa/không được ghi sổ | **Không** dừng toàn bộ |
| `if (amountCents < min) continue` | Bỏ giao dịch quá nhỏ | Vẫn có thể có giao dịch lớn về sau |
| `selected.push(...)` | Tạo một bản ghi kết quả độc lập | Không trả trực tiếp reference mutable không cần thiết |
| `if (selected.length === limit) break` | Đủ số lượng | Tiết kiệm đọc nguồn, có thể đóng iterator |

Ở đây, `break` và `continue` không phải mẹo tối ưu ngẫu nhiên; chúng **phát biểu hợp đồng của quá trình quét**. Tên hàm, tên biến, thứ tự guard và comment về thứ tự dữ liệu khiến vòng lặp dễ hiểu hơn mà không cần đổi sang functional pipeline.

### 3.5. Sơ đồ luồng quét

```mermaid
flowchart TD
    A["Validate options"] --> B{"limit = 0?"}
    B -- "Có" --> Z["Trả [] không đọc nguồn"]
    B -- "Không" --> C["Đọc giao dịch kế tiếp"]
    C --> D{"Đã hết nguồn?"}
    D -- "Có" --> R["Trả kết quả"]
    D -- "Không" --> E{"occurredAtMs < cutoff?"}
    E -- "Có" --> R
    E -- "Không" --> F{"POSTED và amount >= min?"}
    F -- "Không" --> C
    F -- "Có" --> G["Đưa vào kết quả"]
    G --> H{"Đủ limit?"}
    H -- "Có" --> R
    H -- "Không" --> C
```

Sơ đồ giúp phân biệt **bỏ qua một phần tử** và **kết thúc toàn bộ vòng lặp**. Khi review, hãy kiểm tra thứ tự của điều kiện cutoff so với các điều kiện lọc: dù giao dịch ở ngoài cutoff có `status` gì, nguồn đã sắp xếp cho phép dừng ngay.

## 4. Vì sao `filter` + `slice` chưa chắc thay thế tốt?

Có thể viết phiên bản với mảng:

```ts
function findWithPipeline(
  transactions: ReadonlyArray<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);

  return transactions
    .filter(tx => tx.occurredAtMs >= options.cutoffInclusiveMs)
    .filter(tx =>
      tx.status === "POSTED"
      && tx.amountCents >= options.minAmountCents
    )
    .slice(0, options.limit)
    .map(tx => ({
      id: tx.id,
      occurredAtMs: tx.occurredAtMs,
      amountCents: tx.amountCents
    }));
}
```

Với **mảng đã sắp xếp, đầu vào hợp lệ và phép tính thuần**, code này có thể trả **cùng danh sách kết quả**. Nhưng:

- `Array.prototype.filter` duyệt **toàn bộ mảng** trước khi `slice` được gọi.
- Nó tạo các **mảng trung gian** tương ứng với các lần filter và slice.
- Nó không dùng tính chất “đã ra ngoài cutoff thì phần sau đều cũ hơn”.
- Khi `limit=0`, pipeline vẫn chạy các filter trước khi `slice(0, 0)`.
- Nó chỉ nhận mảng sẵn có, trong khi `for...of` làm việc với **Iterable** có thể lấy dữ liệu theo từng phần.

Đối với mảng **nhỏ**, việc tạo các mảng trung gian có thể chẳng đáng kể; pipeline thậm chí rõ hơn với biến đổi thuần. Đối với nguồn lớn/stream, muốn dừng sớm hoặc hạn chế phân bổ bộ nhớ, vòng lặp tường minh thường có lợi.

**Đừng suy ra `for...of` luôn nhanh hơn** `filter`/`map`. Engine, kích thước dữ liệu, khả năng tối ưu JIT, hình dạng object và cách triển khai nguồn có thể thay đổi kết quả. Cần kiểm chứng bằng benchmark/profiling theo tải thực tế.

### `find` và `some` cũng có thể dừng sớm

Không phải chỉ vòng lặp tường minh mới có short-circuit:

```ts
const firstPosted = transactions.find(
  tx => tx.status === "POSTED"
);
const hasReversal = transactions.some(
  tx => tx.status === "REVERSED"
);
```

Nếu nhu cầu đơn giản chỉ là “phần tử đầu” hoặc “có phần tử nào”, `find`/`some` có thể rõ hơn `for`. Vấn đề của ca quét là kết hợp **nhiều điều kiện dừng**, **nhiều kết quả**, **nguồn Iterable** và hợp đồng không đọc thừa. Chọn công cụ theo **bài toán**, không theo sở thích cú pháp.

## 5. Kiểm thử tính dừng sớm: chỉ so sánh kết quả là chưa đủ

Một test chỉ kiểm tra hai hàm trả cùng danh sách có thể bỏ qua một thay đổi quan trọng: bản mới vô tình **đọc hết hàng triệu dòng** trước khi trả hai kết quả. Nếu nguồn là iterator gắn với cursor, điều đó ảnh hưởng hiệu năng và tài nguyên.

### 5.1. Fixture TypeScript và Vitest

```ts
import { describe, expect, it } from "vitest";

const transactions: ReadonlyArray<Transaction> = [
  { id: "PENDING", occurredAtMs: 4000,
    status: "PENDING", amountCents: 99000 },
  { id: "SMALL", occurredAtMs: 3000,
    status: "POSTED", amountCents: 49000 },
  { id: "HIT_A", occurredAtMs: 2000,
    status: "POSTED", amountCents: 70000 },
  { id: "HIT_B", occurredAtMs: 1000,
    status: "POSTED", amountCents: 55000 },
  { id: "OLD", occurredAtMs: 999,
    status: "POSTED", amountCents: 200000 },
  { id: "OLDER", occurredAtMs: 800,
    status: "POSTED", amountCents: 300000 }
];

const options: ScanOptions = {
  cutoffInclusiveMs: 1000,
  minAmountCents: 50000,
  limit: 2
};
```

Giao dịch `HIT_B` ở **đúng cutoff** phải được chọn; giao dịch `OLD` có số tiền rất lớn nhưng **cũ hơn cutoff** phải bị loại. Đây là ví dụ phân biệt lỗi dùng `<=` thay vì `<`.

### 5.2. Test kết quả tương đương trên mảng

```ts
describe("high-value transaction scan", () => {
  it("giữ kết quả và thứ tự trước/sau", () => {
    const expected: SelectedTransaction[] = [
      { id: "HIT_A", occurredAtMs: 2000, amountCents: 70000 },
      { id: "HIT_B", occurredAtMs: 1000, amountCents: 55000 }
    ];

    expect(findHighValueBefore(transactions, options))
      .toEqual(expected);
    expect(findHighValueTransactions(transactions, options))
      .toEqual(expected);
  });

  it("vẫn kiểm tra tham số trước khi duyệt", () => {
    expect(() => findHighValueTransactions(transactions, {
      ...options, limit: -1
    })).toThrow("Invalid result limit");

    expect(() => findHighValueTransactions(transactions, {
      ...options, minAmountCents: Number.NaN
    })).toThrow("Invalid minimum amount");
  });
});
```

Nếu test chỉ so sánh `findHighValueBefore(...) === findHighValueTransactions(...)` mà không có kết quả độc lập, cả hai có thể cùng sai. Kết quả mong đợi nên được suy ra từ **hợp đồng đã xác nhận**.

### 5.3. Test chính xác những phần tử đã được đọc

Tạo generator ghi lại mỗi lần nguồn thực sự đưa phần tử:

```ts
function* tracedTransactions(
  items: ReadonlyArray<Transaction>,
  visited: string[],
  onClose: () => void
): Generator<Transaction> {
  try {
    for (const item of items) {
      visited.push(item.id);
      yield item;
    }
  } finally {
    onClose();
  }
}
```

Bây giờ kiểm tra vòng `for...of` dừng ngay khi đủ hai kết quả:

```ts
it("không đọc bản ghi sau khi đã đủ limit", () => {
  const visited: string[] = [];
  let closed = 0;

  const result = findHighValueTransactions(
    tracedTransactions(transactions, visited, () => { closed++; }),
    options
  );

  expect(result.map(tx => tx.id)).toEqual(["HIT_A", "HIT_B"]);
  expect(visited).toEqual(["PENDING", "SMALL", "HIT_A", "HIT_B"]);
  expect(closed).toBe(1);
});
```

`OLD` và `OLDER` không được yield. Với **generator đồng bộ**, khi `for...of` thoát sớm bằng `break`, JavaScript gọi `return()` của iterator (nếu có), khiến khối `finally` trong generator được thực thi. Do đó test đồng thời kiểm tra **không đọc thừa** và **đóng iterator**.

Kiểm tra điều kiện dừng theo cutoff khi chưa đạt limit:

```ts
it("ngừng ở bản ghi đầu tiên cũ hơn cutoff", () => {
  const visited: string[] = [];

  const found = findHighValueTransactions(
    tracedTransactions(transactions, visited, () => {}),
    { ...options, limit: 10 }
  );

  expect(found.map(tx => tx.id)).toEqual(["HIT_A", "HIT_B"]);
  expect(visited).toEqual([
    "PENDING", "SMALL", "HIT_A", "HIT_B", "OLD"
  ]);
  // OLD được đọc để biết đã vượt cutoff; OLDER không được đọc.
});
```

Trường hợp `limit=0` thậm chí không bắt đầu duyệt:

```ts
it("limit=0 không khởi chạy iterator", () => {
  let started = 0;

  function* source(): Generator<Transaction> {
    started++;
    yield transactions[0];
  }

  const found = findHighValueTransactions(source(), {
    ...options, limit: 0
  });

  expect(found).toEqual([]);
  expect(started).toBe(0);
});
```

Những test này hữu ích khi **số lần đọc là một phần của hợp đồng hiệu năng/tài nguyên**. Nếu nguồn chỉ là mảng nhỏ đã có sẵn và không có yêu cầu dừng sớm, có thể không cần test mức độ chi tiết như vậy.

## 6. Tại sao thứ tự dữ liệu quyết định tính đúng của `break`?

Trong ca quét, `break` khi `tx.occurredAtMs < cutoff` chỉ đúng nếu dữ liệu **đã được sắp giảm dần**. Một nguồn không có thứ tự có thể chứa:

```text
t=4000: hợp lệ
t=900:  cũ, làm break
t=3000: hợp lệ nhưng bị bỏ sót
```

Thay `for` bằng `filter` có thể vô tình “sửa” bug bỏ sót vì filter duyệt hết; nhưng điều đó cũng **đổi số lượng bản ghi được đọc và có thể là quy tắc nghiệp vụ dự kiến**. Không gọi đây là refactoring bảo toàn hành vi khi chưa xác định hợp đồng nguồn.

### Ba hướng xử lý tùy bối cảnh

1. **Nguồn đảm bảo thứ tự:** repository/query đặt `ORDER BY occurred_at DESC` cùng tiêu chí tie-break thích hợp; test tích hợp xác nhận dữ liệu thực có đúng thứ tự.
2. **Nguồn không đảm bảo thứ tự:** không dùng `break` theo cutoff; quét hết hoặc sắp xếp trước theo quy tắc đã xác nhận.
3. **Nguồn có cursor phân trang:** thiết kế API/limit để dừng truy vấn ở tầng dữ liệu, xử lý trang rỗng, lỗi truy vấn, snapshot consistency và đóng cursor.

Nếu thời điểm trùng nhau và cần thứ tự xác định cho phân trang, có thể phải sắp theo cặp `(occurredAtMs DESC, id DESC)` hoặc một khóa phù hợp với storage. Đây là **chi tiết hợp đồng dữ liệu**, không phải chuyện chỉ thay cú pháp vòng lặp.

## 7. Vòng lặp bất đồng bộ: giữ thứ tự bằng `for await...of` và `await`

Một nguồn async như cursor database, stream hoặc message reader có thể đưa bản ghi theo từng phần. Khi công việc cho mỗi phần tử có **tác dụng phụ phải được thực hiện tuần tự**, `for await...of` giúp nhìn rõ cả nơi chờ dữ liệu lẫn nơi chờ side effect.

Giả sử hệ thống xuất **tối đa N đơn đã thanh toán** sang một sink. Các đơn chưa thanh toán bị bỏ qua; mỗi lần xuất phải **hoàn tất** trước khi bắt đầu xuất đơn tiếp theo; thất bại phải làm Promise reject.

### 7.1. Luồng xử lý tường minh

```ts
type ExportOrder = Readonly<{
  id: string;
  status: "OPEN" | "PAID";
}>;

async function exportPaidOrders(
  source: AsyncIterable<ExportOrder>,
  send: (orderId: string) => Promise<void>,
  maxToExport: number
): Promise<number> {
  if (!Number.isSafeInteger(maxToExport) || maxToExport < 0) {
    throw new Error("Invalid export limit");
  }
  if (maxToExport === 0) return 0;

  let exported = 0;

  for await (const order of source) {
    if (order.status !== "PAID") continue;

    await send(order.id);
    exported++;

    if (exported === maxToExport) break;
  }

  return exported;
}
```

**Điều khiển luồng có ý nghĩa:**

- `continue` không ngăn đọc đơn tiếp theo, chỉ bỏ qua đơn chưa thanh toán.
- `await send` bảo đảm **đơn trước hoàn tất** rồi mới bắt đầu gửi đơn sau.
- `exported++` chỉ diễn ra **sau khi send resolve**; lỗi send không bị tính thành công.
- `break` dừng đọc khi đủ số lần xuất.
- Nếu nguồn là async generator có `finally`, thoát vòng sớm bằng `break` sẽ kích hoạt đóng async iterator theo giao thức.
- `maxToExport=0` không tạo hoạt động đọc nguồn.

Đây là xử lý tuần tự **theo hợp đồng minh họa**. Nếu yêu cầu là throughput cao, có thể cần concurrency có giới hạn và idempotency; không mặc định mọi tác vụ async đều cần chạy tuần tự.

### 7.2. Vì sao `forEach(async ...)` không tương đương?

```ts
// Phản ví dụ: forEach không chờ các Promise callback hoàn tất.
async function unsafeExport(
  orders: ExportOrder[],
  send: (orderId: string) => Promise<void>
): Promise<void> {
  orders.forEach(async order => {
    if (order.status === "PAID") {
      await send(order.id);
    }
  });
  // Hàm có thể hoàn tất khi send còn đang chạy.
}
```

`Array.prototype.forEach` không chờ Promise trả về từ callback. Thứ tự hoàn tất có thể khác thứ tự mảng; lỗi của callback có thể không được propagate về Promise của `unsafeExport`. Thay bằng `Promise.all(orders.map(...))` sẽ **chờ các Promise**, nhưng nó **khởi chạy nhiều tác vụ đồng thời** và không bảo đảm side effect hoàn tất theo thứ tự.

Điều đúng cần hỏi: **hợp đồng là tuần tự, song song không giới hạn, hay song song có giới hạn?** Chọn vòng lặp hoặc concurrency pool theo câu trả lời, không chỉ theo số dòng.

### 7.3. Test thứ tự, giới hạn và cleanup của async generator

```ts
import { describe, expect, it } from "vitest";

describe("exportPaidOrders", () => {
  it("xuất tuần tự và đóng nguồn khi đủ limit", async () => {
    const trace: string[] = [];

    async function* orders(): AsyncGenerator<ExportOrder> {
      try {
        for (const order of [
          { id: "OPEN", status: "OPEN" as const },
          { id: "A", status: "PAID" as const },
          { id: "B", status: "PAID" as const },
          { id: "C", status: "PAID" as const }
        ]) {
          trace.push("read:" + order.id);
          yield order;
        }
      } finally {
        trace.push("close");
      }
    }

    const count = await exportPaidOrders(
      orders(),
      async id => { trace.push("send:" + id); },
      2
    );

    expect(count).toBe(2);
    expect(trace).toEqual([
      "read:OPEN", "read:A", "send:A",
      "read:B", "send:B", "close"
    ]);
  });

  it("lỗi send được propagate, nguồn được đóng", async () => {
    const trace: string[] = [];

    async function* orders(): AsyncGenerator<ExportOrder> {
      try {
        yield { id: "A", status: "PAID" };
        yield { id: "B", status: "PAID" };
      } finally {
        trace.push("close");
      }
    }

    await expect(
      exportPaidOrders(
        orders(),
        async id => {
          trace.push("send:" + id);
          if (id === "A") throw new Error("Export failed");
        },
        2
      )
    ).rejects.toThrow("Export failed");

    expect(trace).toEqual(["send:A", "close"]);
  });
});
```

Test giả lập không gọi dịch vụ ngoài. Khi thay bằng cursor hoặc network stream thật, cần xác nhận **iterator.return()/close()** có đóng tài nguyên như hợp đồng của thư viện; tránh giả định mọi AsyncIterable đều tự giải phóng kết nối sau `break`. Nếu cleanup cũng gặp lỗi, phải xác định **chính sách ưu tiên lỗi** và test phù hợp.

### 7.4. Tính tuần tự và tính đúng khi retry

Một lần `send` thành công có thể đã gây tác dụng phụ rồi callback vẫn trả lỗi do timeout. **Retry** mà không có idempotency có thể gửi hai lần. Việc dùng `for await` giúp giữ thứ tự, nhưng không tự bảo đảm exactly-once, atomic commit hay khả năng phục hồi. Cần hợp đồng retry, idempotency key và transaction/outbox theo hệ thống thực tế.

## 8. Retry cũng là trường hợp nên giữ vòng lặp có điều kiện dừng rõ

Một vòng thử lại thường có nhiều nhánh: lỗi nào được retry, khi nào hết lượt, có delay hay hủy giữa chừng? Ẩn hết chúng vào một `reduce` hoặc callback đệ quy khó đọc có thể làm luồng lỗi khó kiểm chứng.

```ts
async function retryOperation<T>(
  action: () => Promise<T>,
  isRetryable: (error: unknown) => boolean,
  waitBeforeNextAttempt: (attempt: number) => Promise<void>,
  maxAttempts: number
): Promise<T> {
  if (!Number.isSafeInteger(maxAttempts) || maxAttempts <= 0) {
    throw new Error("Invalid attempt limit");
  }

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await action();
    } catch (error) {
      if (attempt === maxAttempts || !isRetryable(error)) {
        throw error;
      }
      await waitBeforeNextAttempt(attempt);
    }
  }

  throw new Error("Unreachable retry state");
}
```

Điểm cần đọc được trực tiếp:

- `maxAttempts` là **tổng số lần gọi**, không phải số lần retry sau lần đầu.
- `return await action()` giữ rejection trong phạm vi `try/catch` để phân loại lỗi.
- Lỗi **không retryable** hoặc đã hết lượt sẽ được throw.
- Delay chỉ diễn ra **giữa các lượt**, không sau lượt cuối.
- Nếu `waitBeforeNextAttempt` thất bại, lỗi delay được propagate, không bị âm thầm bỏ qua.
- Hành vi hủy, timeout, jitter và chính sách idempotency phải được bổ sung theo yêu cầu thật.

Một thay đổi “refactor” từ vòng lặp trên thành `Promise.all` sẽ **khởi chạy nhiều lần action cùng lúc** và hoàn toàn khác ngữ nghĩa retry tuần tự. Đừng đổi điều khiển luồng khi chỉ muốn làm code ngắn hơn.

## 9. Điều khiển tài nguyên: `break`, `return` và `finally`

Với iterator, generator, file, cursor, stream hoặc một connection có vòng đời rõ, điều kiện dừng phải gắn với **cleanup**.

### 9.1. Iterator/generator có `finally`

```ts
function* readWithCleanup(
  values: ReadonlyArray<number>,
  onClose: () => void
): Generator<number> {
  try {
    for (const value of values) yield value;
  } finally {
    onClose();
  }
}

let closeCount = 0;
for (const value of readWithCleanup(
  [1, 2, 3], () => { closeCount++; }
)) {
  if (value === 2) break;
}
// closeCount === 1
```

Với **generator**, `break` khiến iterator được đóng theo giao thức và khối `finally` chạy. Nhưng không phải mọi custom iterator đều có cơ chế giải phóng tương tự. Cần xem contract của thư viện: `return()` có tồn tại không, có thực sự đóng cursor không, và khi có lỗi cleanup có ghi nhận phù hợp không?

### 9.2. Không tạo tài nguyên trước khi cần và bỏ quên nó

Nếu `limit=0`, hàm quét trả `[]` trước khi bắt đầu duyệt. Nhưng **nếu caller đã mở một cursor trước khi truyền vào**, việc trả sớm không bảo đảm cursor đã đóng. Thiết kế API có thể cần **factory tạo cursor sau khi kiểm tra tham số**, hoặc ranh giới `try/finally` của caller để đóng nguồn dù chưa duyệt.

Ví dụ về nguyên tắc quản lý tài nguyên, không phụ thuộc một thư viện cụ thể:

```ts
interface Cursor<T> {
  readNext(): Promise<T | undefined>;
  close(): Promise<void>;
}

async function withCursor<T, R>(
  createCursor: () => Promise<Cursor<T>>,
  work: (cursor: Cursor<T>) => Promise<R>
): Promise<R> {
  const cursor = await createCursor();
  try {
    return await work(cursor);
  } finally {
    await cursor.close();
  }
}
```

Điểm quan trọng là **nơi mở nguồn chịu trách nhiệm đóng nguồn**, không để phần tính toán thuần biết các chi tiết DB. Nếu `close()` cũng lỗi sau khi `work` đã lỗi, hành vi lỗi cần được xác định rõ: code dùng `finally` có thể phát sinh thêm lỗi, không tự bảo đảm lỗi gốc là lỗi được báo ra. Trường hợp quan trọng cần test và quy tắc log/cleanup.

### 9.3. `continue` không được bỏ qua bước cleanup thủ công

Nếu mỗi lần lặp tạo một tài nguyên riêng, dùng `continue` trước khi đóng tài nguyên có thể làm rò:

```ts
for (const task of tasks) {
  const handle = await acquireHandle(task);
  try {
    if (task.shouldSkip) continue;
    await processWithHandle(task, handle);
  } finally {
    await handle.close();
  }
}
```

`finally` chạy cả khi `continue` hoặc `break` thoát khỏi vùng `try`. Nhưng nếu handle được mở **trước** `try` và `acquireHandle` gặp lỗi, không có handle để đóng; đó là trạng thái hợp lệ cần phân biệt. Tương tự, nếu process lỗi, cleanup vẫn được gọi nhưng cần chính sách xử lý lỗi cleanup.

## 10. Hiệu năng: chứng minh thay vì đoán

Thường có ba khía cạnh riêng: **độ phức tạp**, **phân bổ bộ nhớ** và **hành vi I/O**.

### 10.1. So sánh công việc của hai cách quét

Giả sử nguồn có `n` giao dịch, cần lấy tối đa `k` kết quả, gặp bản ghi đầu tiên cũ hơn cutoff sau `m` phần tử.

| Cách làm | Số phần tử phải xét | Bộ nhớ phụ | Lưu ý |
| --- | --- | --- | --- |
| `for...of` với `break` | Đến cutoff hoặc khi đủ `k`; trường hợp xấu O(n) | O(k) cho kết quả | Có thể dừng iterator/cursor |
| `filter → filter → slice → map` trên mảng | Filter đầu tiên duyệt toàn bộ `n` phần tử | Có thể O(n) cho mảng trung gian | Rõ cho dữ liệu nhỏ, không dừng sớm |
| `find`/`some` | Dừng ở phần tử đầu phù hợp | O(1) nếu không tạo kết quả lớn | Chỉ dùng cho câu hỏi “đầu tiên/có tồn tại” |
| SQL/query có `WHERE`, `ORDER BY` và `LIMIT` | Tùy plan/index của database | Phụ thuộc DB/cursor | Có thể hiệu quả nhất nếu đẩy lọc xuống storage |
| Iterator pipeline hỗ trợ `takeWhile`/`take` | Có thể dừng sớm nếu lazy và triển khai đúng | Tùy API | Cần kiểm tra runtime, semantics và close |

Đây là **ước lượng thuật toán**, không phải benchmark của một engine hay database cụ thể. Phần tử được trả ra vẫn cần O(k) bộ nhớ nếu kết quả là mảng. Việc pipeline trong JavaScript tạo nhiều mảng trung gian có thể có chi phí, nhưng JIT/cache và kích thước tải thực quyết định khác biệt cuối cùng.

### 10.2. Thứ cần đo

- Thời gian xử lý ở kích thước dữ liệu và phân bố phù hợp production.
- Số bản ghi mà repository/cursor đã đọc, số trang hoặc query được gọi.
- Bộ nhớ peak, số object trung gian và hoạt động garbage collection nếu cần.
- Tốc độ khi nhiều request đồng thời, không chỉ một vòng đơn lẻ.
- Tỷ lệ dừng sớm: thường gặp `limit` trước, cutoff trước hay phải duyệt hết?
- Chi phí xử lý và kết nối bên ngoài so với chi phí vòng lặp trong JavaScript.
- Tác động khi nguồn không sắp xếp hoặc cần sort: sort thường O(n log n) và có thể chi phối chi phí.

Không tối ưu theo một benchmark cực nhỏ với mảng 10 phần tử nếu ứng dụng thực đang chờ database hoặc network. Cũng không để tối ưu làm đổi thứ tự side effect, dữ liệu đầu ra hoặc ngoại lệ.

### 10.3. Thời điểm hợp lý để gộp vòng lặp

Nếu một pipeline đang tạo nhiều mảng trung gian và profiling cho thấy **bộ nhớ hoặc thời gian là vấn đề**, gộp thành một vòng duyệt có thể hợp lý. Tuy nhiên, nếu `map`/`filter` ngắn, thuần và dễ review, giữ pipeline thường giúp bảo trì tốt hơn. **Hiệu năng là một lý do có thể kiểm chứng, không phải lý do mặc định để giữ mọi `for`**.

## 11. Liên hệ với các code smell khác

| Smell | Liên hệ với vòng lặp khó hiểu | Kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Một vòng lặp vừa validate, tính tiền, gọi gateway, ghi trạng thái | Có thể Extract Function phần thuần, vẫn giữ control flow ở nơi điều phối? |
| **Duplicate Code** | Nhiều vòng lặp tính cùng một quy tắc ở nhiều nơi | Có cùng ngữ nghĩa và điều kiện biên hay chỉ giống cú pháp? |
| **Large Class** | Một service có nhiều vòng lặp xử lý các trách nhiệm độc lập | Dữ liệu/hành vi có chủ sở hữu khác nhau? |
| **Feature Envy** | Vòng lặp đọc nhiều trường của một đối tượng khác để quyết định hành vi | Hành vi thuộc domain object, policy hay use case? |
| **Shotgun Surgery** | Thay tiêu chí chọn giao dịch phải sửa nhiều vòng lặp | Có cần một hàm predicate/policy chung có tên? |
| **Mutable Data** | Vòng lặp cập nhật nhiều biến trạng thái/caches rời rạc | Có invariant và một owner kiểm soát mutation không? |
| **Comments Masking Problems** | Comment “bước 1/2/3” chia một vòng phức tạp | Đặt tên/tách hàm có làm comment thừa mà không mất lý do? |

Không cố đưa mọi vòng lặp vào `reduce` để chữa Duplicate Code: một predicate chung hay domain method có thể là nơi tái sử dụng phù hợp, trong khi **điều kiện dừng và thứ tự tác dụng phụ** vẫn ở use case cụ thể.

## 12. Các bẫy refactoring thường gặp

### 12.1. Coi `break` và `continue` là dấu hiệu cần loại bỏ

`break` có thể chính là hợp đồng “dừng khi đủ dữ liệu”; `continue` có thể chính là “bỏ qua bản ghi không phù hợp nhưng vẫn tìm tiếp”. Điều cần kiểm tra là **điều kiện có tên và đúng thứ tự không**, không phải số lần xuất hiện hai từ khóa.

### 12.2. Dùng `reduce` để giấu điều khiển luồng

```ts
// Phản ví dụ: vẫn đi qua mọi phần tử, dùng trạng thái cờ ẩn.
const result = transactions.reduce(
  (state, tx) => {
    if (state.done) return state;
    // Tự kiểm tra cutoff, limit, trạng thái ...
    return state;
  },
  { done: false, items: [] as SelectedTransaction[] }
);
```

Đối với mảng, `reduce` vẫn gọi callback cho các phần tử còn lại dù `done` đã true. Nó có thể biểu diễn phép tổng hợp tốt, nhưng **không tự cung cấp `break`**. Nếu cần short-circuit thực sự, `for...of`/`find`/iterator lazy có thể rõ hơn.

### 12.3. Bỏ `await` để rút ngắn vòng

```ts
// Không tương đương với vòng gửi tuần tự.
for (const order of orders) {
  void send(order.id);
}
```

Lệnh này khởi chạy công việc nhưng không chờ; luồng lỗi và thứ tự hoàn tất thay đổi. Chỉ dùng kiểu fire-and-forget khi có **cơ chế quản lý job, lỗi, retry, idempotency và shutdown** rõ ràng; không thay thế `await` trong một refactoring chỉ đổi style.

### 12.4. Chuyển tuần tự thành song song không giới hạn

`Promise.all(items.map(send))` khởi chạy nhiều tác vụ cùng lúc, có thể gây quá tải backend, race trên trạng thái chung hoặc thay thứ tự gọi. Khi có yêu cầu throughput, cần **concurrency limit**, backpressure và test số tác vụ cùng lúc thay vì cho rằng “parallel luôn nhanh và đúng”.

### 12.5. Thay `<` thành `<=` khi trích predicate

Trong ví dụ cutoff **inclusive**, điều kiện dừng là `tx.occurredAtMs < cutoff`. Nếu dùng `<=`, bản ghi đúng cutoff sẽ bị bỏ. Test mốc `1000` là phép kiểm tra đơn giản nhưng quan trọng.

### 12.6. Lẫn lộn điều kiện “bỏ qua” và “dừng”

`status !== "POSTED"` chỉ bỏ qua bản ghi hiện tại; không chứng minh các bản ghi sau đều không hợp lệ. Biến `continue` thành `break` có thể bỏ mất giao dịch hợp lệ. Ngược lại, cutoff trên nguồn có sắp xếp cho phép `break`; dùng `continue` sẽ đọc thừa toàn bộ phần dữ liệu cũ.

### 12.7. Dùng `limit=0` nhưng vẫn đọc nguồn

Một hàm tạo iterator hoặc truy vấn trước rồi mới xét limit có thể thực hiện I/O không cần thiết. Thời điểm tạo cursor và trách nhiệm đóng nằm ở boundary; cần test phù hợp với implementation thực.

### 12.8. Quên rằng closure/iterator có tác dụng phụ

Đọc generator có thể tăng bộ đếm, đọc page, khóa tài nguyên hoặc phát event. Chuyển từ vòng dừng sớm sang pipeline eager có thể làm **thay đổi hành vi quan sát được**, không chỉ tăng CPU. Phải xác định những side effect đó có hợp lệ và cần giữ không.

### 12.9. Tách quá nhiều helper nhỏ làm mất dòng chảy

`processTransaction()` gọi `checkCutoff()`, `checkStatus()`, `checkAmount()`, `appendResult()` có thể buộc người đọc nhảy qua nhiều file để hiểu một vòng 10 dòng. Chỉ trích các phần có **tên miền rõ, quy tắc chung hoặc độ phức tạp đáng kể**; giữ các quyết định dừng quan trọng gần vòng lặp.

### 12.10. Tối ưu sai tầng

Nếu nguồn là database lớn, việc đưa `WHERE`/`ORDER BY`/`LIMIT` vào truy vấn có thể quan trọng hơn lựa chọn `for` hay `filter` trong JavaScript. Nhưng đẩy điều kiện xuống DB phải kiểm tra **semantic null, timezone, collation, snapshot, thứ tự và hợp đồng phân trang**; không âm thầm đổi kết quả.

## 13. Quy trình ra quyết định giữ hay thay vòng lặp

```mermaid
flowchart TD
    A["Thấy vòng lặp khó đọc hoặc pipeline dài"] --> B["Ghi kết quả, dừng, thứ tự, lỗi"]
    B --> C["Xác định nguồn, kích thước và side effects"]
    C --> D{"Có short-circuit hoặc điều khiển I/O?"}
    D -- "Có" --> E["Ưu tiên vòng lặp/iterator rõ nghĩa"]
    D -- "Không" --> F["So sánh map/filter/reduce/find với vòng lặp"]
    E --> G["Đơn giản hóa guard, continue, break và tên biến"]
    F --> G
    G --> H["Khóa hành vi bằng test trước/sau"]
    H --> I["Test số phần tử đọc, thứ tự, cleanup khi cần"]
    I --> J{"Có ràng buộc hiệu năng?"}
    J -- "Có" --> K["Benchmark/profiling tải thật"]
    J -- "Không" --> L["Ưu tiên sự dễ đọc, ít phụ thuộc"]
    K --> M{"Hợp đồng và lợi ích đều đạt?"}
    L --> M
    M -- "Không" --> N["Xem lại abstraction/giữ cách cũ"]
    M -- "Có" --> O["Hoàn tất refactor có bằng chứng"]
```

### Bước 1 — Viết hợp đồng trước khi đổi style

Ai bảo đảm thứ tự nguồn? Điều kiện nào bỏ qua, điều kiện nào dừng? Kết quả có giới hạn? Có thể có lỗi hoặc callback bất đồng bộ? Một vòng lặp đã tối ưu bằng short-circuit có thể bị đổi ngữ nghĩa khi chuyển pipeline.

### Bước 2 — Phân biệt complexity với sự thiếu tên gọi

Một vòng `while` có nhiều cờ có thể chỉ cần đổi sang `for...of` và guard clause. Một vòng `for` thực hiện nhiều nghiệp vụ có thể cần Extract Function hoặc Move Method. Không dùng cùng một giải pháp cho cả hai.

### Bước 3 — Xác nhận đầu vào và trường hợp biên

Với quét giao dịch: đầu vào sorted, cutoff inclusive, min inclusive, limit=0, status khác POSTED, số lượng ít hơn limit, dữ liệu rỗng, nguồn có thể throw. Với async: thứ tự, lỗi, cancellation và tài nguyên.

### Bước 4 — Test đúng mức quan sát

Với phép tính thuần trên mảng: kiểm tra đầu ra và lỗi là cơ bản. Với nguồn lazy/stream: kiểm tra số phần tử đọc và cleanup. Với async side effect: kiểm tra trace và failure path. **Không ép mọi vòng lặp phải có cùng một bộ test chi tiết** nếu không có hợp đồng tương ứng.

### Bước 5 — Đo khi hiệu năng là một phần lý do

Lấy baseline của implementation cũ, benchmark với dữ liệu đại diện và đo cả bộ nhớ/I/O. Thay đổi chỉ để giảm số dòng mà làm chậm hoặc đọc thừa một nguồn lớn có thể là bước lùi.

### Bước 6 — Review phạm vi trách nhiệm

Một helper điều kiện `isHighValuePosted(tx, min)` có thể tái sử dụng nếu nhiều use case dùng đúng cùng chính sách; còn quyết định cutoff/limit thuộc luồng quét cụ thể. Không tạo một “universalScan(options, callbacks...)” với hàng chục cờ chỉ để gộp mọi vòng lặp.

### Bước 7 — Viết lý do giữ vòng lặp khi không hiển nhiên

Một comment ngắn về **nguồn đã sắp giảm dần nên được break tại cutoff** có thể rất hữu ích. Không cần comment `// lặp qua danh sách` hoặc `// thêm phần tử` khi code đã rõ. Bình luận giữ lý do, test giữ hợp đồng.

## 14. Bài tập thực hành

### Bài tập A — `break` hay `continue`?

Một luồng giao dịch được sắp mới đến cũ, với cutoff=1.000. Bạn gặp lần lượt các giao dịch:

```text
4000: PENDING
3000: POSTED, 20.000 cents
2000: POSTED, 70.000 cents
1000: POSTED, 60.000 cents
 999: POSTED, 500.000 cents
 800: POSTED, 600.000 cents
```

Cần lấy hai giao dịch POSTED ≥50.000 cents trong phạm vi cutoff. Bạn dừng và bỏ qua ở điểm nào? Có cần đọc bản ghi 999 không?

*Gợi ý:* `continue` ở PENDING và bản ghi 20.000; thu thập thời điểm 2.000 và 1.000; `break` khi đủ hai kết quả, vì thế **không đọc** 999. Nếu limit cao hơn, 999 được đọc để xác định đã ra ngoài cutoff rồi dừng, không đọc 800.

### Bài tập B — Pipeline nhìn ngắn hơn

Một PR thay vòng `for...of` dừng tại cutoff bằng `records.filter(...).slice(0, 2)`. Unit test kết quả vẫn xanh. Cần thêm test hoặc đo đạc gì trước khi kết luận tốt hơn?

*Gợi ý:* Số bản ghi/DB page đã đọc, iterator được đóng khi đủ kết quả, peak memory, thời gian ở kích thước thực, điều kiện limit=0 và nguồn có thứ tự. Test bằng traced generator để kiểm tra dừng sớm.

### Bài tập C — Callback async không được chờ

Một service dùng `orders.forEach(async order => await charge(order))` rồi trả response “đã hoàn tất”. Có gì sai và nên chọn cấu trúc nào nếu yêu cầu là **thu tiền tuần tự**?

*Gợi ý:* `forEach` không await Promise callback; dùng `for...of` với `await`, test thứ tự, lỗi và số lần gọi. Với thu tiền thật cần idempotency, transaction/compensation, không chỉ đổi cú pháp.

### Bài tập D — Song song có lợi khi nào?

Bạn cần upload 10.000 ảnh độc lập; backend cho phép tối đa 5 request đồng thời, thứ tự hoàn thành không quan trọng. Có nhất thiết dùng vòng tuần tự không?

*Gợi ý:* Không. Có thể dùng concurrency pool giới hạn 5, retry/idempotency và backpressure phù hợp. `Promise.all` cho toàn bộ 10.000 việc không mặc nhiên đáp ứng giới hạn. Kiểm thử giới hạn tác vụ đang chạy.

### Bài tập E — Lỗi iterator khi thoát sớm

Một adapter mở DB cursor, tạo generator rồi trả cho use case. Use case tìm được hai kết quả và `break`, nhưng connection không được trả về pool. Cần điều tra gì?

*Gợi ý:* Iterator có `return()/finally` đóng cursor không? Ai mở, ai đóng? Khi lỗi giữa chừng, `finally` có chạy không? Thêm integration test tài nguyên, không chỉ test danh sách trả về.

### Bài tập F — Vòng lặp có cờ dừng khó hiểu

Hàm dùng `while (!done)`; ở mỗi nhánh cập nhật `done`, `found`, `index`. Bạn muốn refactor mà không đổi hành vi. Phác thảo quy trình.

*Gợi ý:* Ghi invariant và các trường hợp dừng; test biên và side effect; đổi sang vòng có điều kiện rõ, dùng guard/continue/break; so sánh số phần tử xử lý và cleanup; benchmark nếu hiệu năng là lý do refactor.

### Bài tập G — Ngữ nghĩa phụ thuộc dữ liệu sorted

Một repository thay `ORDER BY created_at DESC` thành không có `ORDER BY`, trong khi vòng quét vẫn `break` khi gặp bản ghi cũ. Test mảng tự sắp xếp vẫn xanh. Lỗi có thể là gì?

*Gợi ý:* Có thể bỏ sót bản ghi mới xuất hiện sau bản ghi cũ trong thứ tự không xác định. Tạo integration test với dữ liệu out-of-order, xác nhận sorting contract và tie-breaker; không chỉ “sửa” vòng lặp mà bỏ qua nguồn dữ liệu.

### Bài tập H — Thử lại và idempotency

Một thao tác gửi lệnh thanh toán được retry 3 lần khi timeout. Request đầu có thể đã thành công ở hệ thống đối tác nhưng response bị mất. Việc viết vòng `for` rõ ràng đã đủ an toàn chưa?

*Gợi ý:* Không. Cần idempotency key và hợp đồng xác nhận kết quả; kiểm soát retryable errors, timeout, backoff, cancellation, test không tạo giao dịch trùng. Vòng lặp giúp trình bày luồng nhưng không thay thế thiết kế giao dịch.

### Mẫu phiếu review vòng lặp

```text
Vòng lặp:            findHighValueTransactions
Ý định:              Lấy tối đa N giao dịch POSTED >= min trong cutoff
Nguồn:               Iterable đã sắp occurredAtMs giảm dần
Đầu vào hợp lệ:       cutoff/min/limit là số nguyên an toàn không âm
Bỏ qua một bản ghi:   PENDING/REVERSED hoặc amount < min
Dừng cả vòng:         occurredAtMs < cutoff hoặc đủ limit
Biên:                cutoff inclusive, min inclusive, limit=0
Đầu ra:              Danh sách snapshot theo thứ tự nguồn
Side effects:        Đọc iterator, có thể cần close; không I/O trong body
Hợp đồng hiệu năng:   Không đọc phần tử sau khi đã đủ kết quả
Rủi ro:              Nguồn mất thứ tự, iterator không close, số quá lớn
Kỹ thuật chọn:        for...of + guard + continue/break
Test:                 Kết quả, biên, visited, finally, iterator start
Đo hiệu năng:         Số phần tử, memory, CPU/I/O trên tải đại diện
Điều không làm:       Không đổi chính sách, cutoff, thứ tự hay lỗi
```

## Ghi nhớ

**Giữ vòng lặp tường minh khi điều khiển luồng hoặc hiệu năng là một phần có ý nghĩa của hợp đồng.** `break` giúp dừng ở cutoff hoặc khi đủ kết quả; `continue` giúp bỏ qua phần tử mà vẫn tiếp tục tìm; `await` trong vòng lặp làm rõ trình tự tác dụng phụ; `finally` và giao thức iterator giúp quản lý tài nguyên. Một pipeline `map/filter/reduce` có thể rất phù hợp cho phép biến đổi thuần trên mảng nhỏ, nhưng không phải thay thế tự động cho dừng sớm, stream hay retry. Hãy kiểm chứng bằng **đầu vào có thứ tự, test kết quả và điều kiện biên, trace số lần đọc, cleanup, test bất đồng bộ và profiling thực tế**. Refactoring thành công là làm luồng dễ hiểu và dễ bảo trì hơn **mà không đánh mất khả năng dừng đúng lúc, thứ tự tác dụng phụ hoặc giới hạn tài nguyên cần thiết**.
