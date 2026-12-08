# Phân tích vòng lặp làm đồng thời lọc, biến đổi, tích lũy và cập nhật trạng thái

Một vòng lặp xử lý đơn hàng có thể làm bốn việc trong cùng vài chục dòng: **bỏ qua đơn không hợp lệ**, **tạo dữ liệu xuất báo cáo**, **cộng tổng doanh thu**, rồi **đánh dấu đơn đã xuất**. Khi doanh thu sai, không rõ lỗi nằm ở điều kiện lọc, phép tính giá hay bản ghi trạng thái. Khi cần đổi chính sách xuất, sửa một nhánh `continue` có thể làm thay đổi cả báo cáo lẫn dữ liệu được lưu.

Đây là một tín hiệu của **Confusing Loops** (*vòng lặp khó hiểu*): một luồng lặp gánh nhiều mục đích, có sự phụ thuộc giữa các biến trung gian, bộ tích lũy và thao tác ghi. Nhưng vòng lặp làm nhiều việc **không tự động là mã xấu**. Có những trường hợp một lần duyệt dữ liệu là chủ đích để tiết kiệm thời gian/bộ nhớ hoặc giữ thứ tự tác dụng phụ. Mục tiêu là **nhìn ra từng trách nhiệm, kiểm chứng hợp đồng và chọn mức tách phù hợp**, thay vì đổi mọi `for` thành chuỗi `filter().map().reduce()`.

Bài học thuộc chương **Vòng lặp khó hiểu** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, hướng đến việc nhận diện code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*, tìm bằng chứng bằng ngữ cảnh, test và chỉ số, rồi refactor có kiểm chứng. Trọng tâm trực tiếp ở đây là **phân tích một vòng lặp đồng thời lọc, biến đổi, tích lũy và cập nhật trạng thái**.

**Kết quả mong đợi:** sau bài, người học có thể vẽ được luồng dữ liệu qua từng lượt lặp, chỉ ra những bất biến phải giữ, xác định điểm side effect, viết test cho thứ tự và trạng thái, phân biệt cách tách bảo toàn hành vi với cách tách làm đổi transaction, và biết khi nào nên giữ một vòng lặp nhưng làm rõ cấu trúc bên trong.

## 1. Bốn trách nhiệm có thể đan xen trong một vòng lặp

Một vòng lặp không chỉ là cấu trúc điều khiển. Nó còn có thể là **đường thực thi của nhiều trách nhiệm**.

| Trách nhiệm | Câu hỏi chính | Dấu hiệu trong code | Rủi ro nếu không rõ |
| --- | --- | --- | --- |
| **Lọc (filter)** | Phần tử nào được xử lý? | `if (...) continue`, `break`, điều kiện nhiều nhánh | Bỏ sót phần tử, lọc nhầm thứ tự, khác hành vi khi dữ liệu thiếu. |
| **Biến đổi (transform/map)** | Một phần tử hợp lệ trở thành dữ liệu gì? | Tính tiền, tạo DTO, định dạng, chuẩn hóa | Công thức thay đổi ngoài ý muốn, sửa trực tiếp object nguồn. |
| **Tích lũy (accumulate/reduce)** | Kết quả toàn bộ batch được tổng hợp thế nào? | `total += ...`, `counts[key]++`, `results.push(...)` | Đếm sai, cộng hai lần, không reset trạng thái giữa lượt. |
| **Cập nhật trạng thái (mutate/side effect)** | Sau xử lý, dữ liệu gốc hoặc thế giới bên ngoài thay đổi gì? | `order.exportedAt = ...`, ghi DB, publish event | Cập nhật quá sớm, thay đổi dữ liệu ở nơi khác qua alias, lỗi giữa chừng để lại trạng thái không nhất quán. |

Một lượt thường đi qua chuỗi:

```text
input → kiểm tra điều kiện → tính giá trị → thêm vào output
                                      ↘ cộng tổng
                                       ↘ cập nhật trạng thái nguồn
```

**Hai ý cần phân biệt:**

- `rows.push(row)` làm thay đổi **mảng kết quả cục bộ** vừa được tạo trong hàm. Đây là một hình thức mutation nhưng thường dễ kiểm soát vì hàm sở hữu mảng và chưa chia sẻ nó.
- `order.exportedAt = timestamp` làm thay đổi **đối tượng đầu vào** có thể được các caller hoặc service khác giữ tham chiếu. Đây là một tác dụng phụ vượt ra ngoài kết quả trả về và phải có hợp đồng rõ ràng.

Vấn đề không nằm ở số dấu `+=` mà nằm ở việc **các thay đổi khác phạm vi và trách nhiệm đang bị đặt vào cùng một luồng khó kiểm tra**.

## 2. Dấu hiệu để nghi vấn, chưa phải phán quyết

Hãy đọc một vòng lặp từ ngoài vào trong và tìm những dấu hiệu sau:

1. **Một điều kiện `continue` chi phối nhiều kết quả.** Sửa điều kiện lọc có thể vừa tăng doanh thu vừa đánh dấu thêm đơn.
2. **Nhiều biến tích lũy có vòng đời khác nhau.** `rows`, `totalVnd`, `countByRegion`, `lastProcessedId` cùng bị sửa; chưa rõ mỗi biến được reset khi nào.
3. **Một phép biến đổi dùng nhiều dữ liệu ngoài iteration.** Công thức dựa vào config/singleton hoặc kết quả đã cộng trước đó.
4. **Đầu vào bị mutate.** Sắp xếp array nguồn, gán field phần tử, xóa item khi đang lặp, thay iterator.
5. **Có I/O hoặc `await` trong loop.** Thứ tự gửi sự kiện, retry và partial failure trở thành phần hợp đồng.
6. **Có cả `break`, `continue`, `return` và ngoại lệ.** Khó xác định phần tử nào đã được xử lý, đã tích lũy và đã cập nhật trước khi kết thúc sớm.
7. **Một thay đổi nhỏ đòi sửa nhiều đoạn trong cùng loop.** Ví dụ thêm trường export phải đổi cả điều kiện, mapper, tổng hợp và cơ chế đánh dấu.
8. **Test chỉ nhìn output cuối**, không kiểm tra những dữ liệu nguồn đã thay đổi hoặc thứ tự cập nhật.

Không có quy tắc “một vòng lặp có trên ba trách nhiệm thì phải chia thành bốn lần duyệt”. Một thuật toán streaming cần đọc hàng triệu bản ghi một lần vẫn có thể là thiết kế tốt, miễn là **các bước bên trong tường minh, hợp đồng về thứ tự rõ và test được**.

## 3. Ca xuyên suốt: một lượt xuất dữ liệu đơn hàng

Giả sử service chuẩn bị một batch xuất đơn đã thanh toán. **Đặc tả giả định** của ví dụ:

1. Chỉ chọn đơn có `status === "paid"`, `archived === false` và `exportedAt === null`.
2. Tính tiền hàng bằng `unitPriceVnd × quantity`.
3. Khách hạng `gold` được giảm **5% trên tiền hàng**, làm tròn xuống đến đồng; hạng `standard` không giảm.
4. Mỗi đơn được chọn tạo một `ExportRow`, theo **thứ tự xuất hiện ban đầu** trong danh sách input.
5. Tích lũy `totalRevenueVnd` và đếm số đơn theo `north`/`south`, **chỉ cho các đơn đã chọn**.
6. Sau khi thêm dòng và cộng tổng, đặt `order.exportedAt = timestamp` trên object nguồn.
7. Dữ liệu đã được kiểm tra tại boundary: giá/số lượng là số nguyên không âm trong miền an toàn, `timestamp` là chuỗi thời điểm hợp lệ theo hợp đồng, ID và region hợp lệ. Đây là điều kiện giả định của ví dụ, **không phải bảo đảm runtime của TypeScript**.

Điểm 6 mô tả **hành vi legacy của hàm chuẩn bị batch**. Trong hệ thống xuất file/ghi dữ liệu thật, đánh dấu “đã xuất” **trước khi file được tạo/gửi thành công** có thể là bug về workflow; chúng ta sẽ **phân biệt việc giữ hành vi cũ trong bước refactor với việc sửa giao dịch nghiệp vụ**.

### 3.1. Các kiểu dữ liệu minh họa

```ts
type Region = "north" | "south";
type OrderStatus = "pending" | "paid" | "cancelled";
type CustomerTier = "standard" | "gold";

type Order = {
  id: string;
  status: OrderStatus;
  archived: boolean;
  exportedAt: string | null;
  region: Region;
  customerTier: CustomerTier;
  unitPriceVnd: number;
  quantity: number;
};

type ExportRow = Readonly<{
  orderId: string;
  region: Region;
  amountVnd: number;
  exportedAt: string;
}>;

type ExportSummary = Readonly<{
  rows: readonly ExportRow[];
  totalRevenueVnd: number;
  countByRegion: Readonly<Record<Region, number>>;
}>;
```

`Order.exportedAt` là field **mutable có chủ đích trong phiên bản hiện tại**. `ExportRow` và `ExportSummary` được khai báo readonly ở cấp TypeScript để khuyến khích chỉ đọc kết quả; điều đó **không deep-freeze runtime** hoặc bảo vệ mọi alias có thể sửa object.

### 3.2. Trước refactoring: tất cả nhiệm vụ ở cùng một vòng lặp

```ts
export function exportOrders(
  orders: Order[],
  timestamp: string
): ExportSummary {
  const rows: ExportRow[] = [];
  let totalRevenueVnd = 0;
  const countByRegion: Record<Region, number> = {
    north: 0,
    south: 0,
  };

  for (const order of orders) {
    // 1. Lọc.
    if (
      order.status !== "paid"
      || order.archived
      || order.exportedAt !== null
    ) continue;

    // 2. Biến đổi: tính giá và tạo bản ghi.
    const subtotalVnd = order.unitPriceVnd * order.quantity;
    const discountVnd = order.customerTier === "gold"
      ? Math.floor(subtotalVnd * 0.05)
      : 0;
    const amountVnd = subtotalVnd - discountVnd;
    const row: ExportRow = {
      orderId: order.id,
      region: order.region,
      amountVnd,
      exportedAt: timestamp,
    };

    // 3. Tích lũy.
    rows.push(row);
    totalRevenueVnd += amountVnd;
    countByRegion[order.region] += 1;

    // 4. Cập nhật trạng thái đối tượng nguồn.
    order.exportedAt = timestamp;
  }

  return { rows, totalRevenueVnd, countByRegion };
}
```

Trong vòng lặp này, **điều kiện lọc, công thức giảm giá, dữ liệu báo cáo, ba phép tích lũy và việc đánh dấu đã xuất** cùng nằm trong một vùng. Mỗi thao tác riêng lẻ khá đơn giản; phần khó là **mối quan hệ giữa chúng**.

Chẳng hạn, nếu một người chuyển `order.exportedAt = timestamp` lên **trước điều kiện lọc**, các đơn pending hoặc archived cũng có thể bị đánh dấu. Nếu chuyển `countByRegion[...]++` lên **trước `continue`**, bảng thống kê sẽ đếm cả đơn không được xuất. Nếu đưa phép tính tiền ra ngoài mà không bảo toàn thời điểm đọc `customerTier`, giá trị có thể thay đổi khi source bị mutate.

## 4. Vẽ lại một lượt xử lý bằng ví dụ số

Xét danh sách theo thứ tự: đơn đã thanh toán ở miền Bắc, đơn chưa thanh toán, đơn gold miền Nam, đơn lưu trữ và một đơn đã được xuất trước đó.

| ID | Trạng thái | Miền / hạng | Giá × SL | Điều kiện khác | Kết quả |
| --- | --- | --- | --- | --- | --- |
| `ORD-01` | paid | north / standard | 100.000 × 2 | Không archived, chưa xuất | Chọn: **200.000đ** |
| `ORD-02` | pending | south / standard | 60.000 × 2 | Chưa xuất | **Bỏ qua**, chưa paid |
| `ORD-03` | paid | south / gold | 150.000 × 2 | Không archived, chưa xuất | Chọn: 300.000 − 15.000 = **285.000đ** |
| `ORD-04` | paid | north / standard | 75.000 × 1 | Archived | **Bỏ qua** |
| `ORD-05` | paid | north / standard | 90.000 × 1 | `exportedAt` đã có giá trị | **Bỏ qua** |

Kết quả của lần gọi đầu:

- `rows` chứa **ORD-01 trước ORD-03**.
- `totalRevenueVnd = 200_000 + 285_000 = 485_000`.
- `countByRegion = { north: 1, south: 1 }`.
- Chỉ `ORD-01` và `ORD-03` được gán `exportedAt = timestamp`.
- Nếu gọi **lần hai với cùng các object sau lần đầu**, hai đơn trên không còn đủ điều kiện và batch mới có **0 dòng**, tổng **0đ**, số đếm hai miền đều bằng 0.

Đó là các **bất biến quan sát được** cần giữ nếu chỉ tái cấu trúc mà không thay đổi chính sách. Một refactor chỉ kiểm tra `totalRevenueVnd` nhưng không kiểm tra `exportedAt` có thể bỏ sót lỗi quan trọng.

### 4.1. Bảng phân tích từng lượt

| Bước | Có đọc từ input? | Có tạo output mới? | Có sửa accumulator? | Có sửa input? |
| --- | --- | --- | --- | --- |
| Kiểm tra `status`, `archived`, `exportedAt` | Có | Không | Không | Không |
| Tính `subtotal` và `discount` | Có | Giá trị cục bộ | Không | Không |
| Tạo `ExportRow` | Có | Có | Không | Không |
| `rows.push`, cộng tiền, tăng count | Có thể đọc `region` | Có, trong mảng kết quả | **Có, local** | Không |
| Gán `order.exportedAt` | Có | Không | Không | **Có, qua tham chiếu nguồn** |

Ở phạm vi loop, `rows` và các biến tổng hợp được tạo mới mỗi lần gọi nên thường không rò sang lần gọi khác. Ngược lại, `Order` do caller sở hữu và được truyền bằng tham chiếu: side effect của hàm **không biến mất khi hàm kết thúc**.

### 4.2. Đường dữ liệu và đường ghi

```mermaid
flowchart TD
    A["Order hiện tại"] --> B{"paid, !archived, chưa exported?"}
    B -- "Không" --> C["Bỏ qua / tiếp tục phần tử kế"]
    B -- "Có" --> D["Tính subtotal và discount"]
    D --> E["Tạo ExportRow"]
    E --> F["Thêm row + cộng doanh thu + đếm region"]
    F --> G["Ghi order.exportedAt trên object nguồn"]
    G --> H["Lặp phần tử tiếp theo"]
    C --> H
```

**Điểm cần tô đậm trong review:** sau `E` và `F`, dòng báo cáo đã hình thành; sau `G`, object nguồn thay đổi, và điều kiện lọc của lần chạy **kế tiếp** cũng thay đổi.

## 5. Đặt câu hỏi trước khi tách vòng lặp

Không nên bắt đầu bằng tìm kiếm `filter()` và `reduce()`. Hãy trả lời sáu câu hỏi:

1. **Đầu vào nào đủ điều kiện?** Điều kiện nào quyết định một phần tử được tính, được đưa vào danh sách và được cập nhật?
2. **Biến đổi có thuần không?** Có chỉ tạo giá trị từ phần tử, hay âm thầm sửa `order`, cache, số đếm dùng chung?
3. **Các bộ tích lũy liên quan thế nào?** Tất cả đếm trên cùng tập phần tử hay một chỉ số phải tính cả phần tử đã bỏ qua?
4. **Side effect diễn ra vào thời điểm nào?** Trước hay sau khi row được tạo, sau I/O, sau khi xác thực cả batch, hoặc sau commit?
5. **Có ràng buộc thứ tự không?** Có yêu cầu giữ thứ tự input, dừng sớm, gửi event đúng thứ tự, hay xử lý một phần khi lỗi?
6. **Đối tượng đầu vào có thể lặp alias không?** Hai vị trí trong mảng có thể trỏ cùng một `Order` không, hoặc object có thể bị sửa từ callback khác không?

### Một công cụ hữu ích: bảng các phép đọc và ghi

| Thành phần | Đọc | Ghi | Chủ sở hữu cần xác định |
| --- | --- | --- | --- |
| `orders` | Vòng lặp duyệt | Không thay kích thước mảng trong ví dụ | Caller |
| `order.status`, `archived` | Điều kiện eligibility | Không | Domain/order owner |
| `order.exportedAt` | Điều kiện eligibility | Hàm xuất dữ liệu cập nhật | Owner của quy trình đánh dấu export |
| `order.unitPriceVnd`, `quantity`, `customerTier` | Công thức giá | Không | Domain/order owner |
| `rows` | Phần return | `push` | Lời gọi `exportOrders` |
| `totalRevenueVnd` | Return | `+=` | Lời gọi `exportOrders` |
| `countByRegion` | Return | Tăng số lượng | Lời gọi `exportOrders` |
| `timestamp` | Tạo row và đánh dấu | Không | Caller, cùng giá trị cho batch |

Từ bảng này có thể thấy **trạng thái nguồn chỉ bị ghi ở một vị trí**, còn các biến tổng hợp là cục bộ. Một bước refactoring an toàn có thể bắt đầu bằng việc **đặt tên logic lọc và biến đổi** mà chưa thay đổi khi nào field nguồn bị ghi.

## 6. Test characterization: bảo vệ cả kết quả lẫn tác dụng phụ

Với hàm cũ, hãy xây test mô tả **hành vi đang có**. Nếu sản phẩm muốn thay chính sách hoặc sửa lỗi “đánh dấu trước khi ghi file”, những yêu cầu mới cần test acceptance và thay đổi riêng; đừng sửa ngầm trong PR chỉ nhằm làm rõ vòng lặp.

### 6.1. Test đủ cả điều kiện lọc, thứ tự và số tiền

```ts
import { expect, it } from "vitest";
import { exportOrders } from "./order-export";

it("lọc, biến đổi, tổng hợp và chỉ đánh dấu đơn đã chọn", () => {
  const timestamp = "2026-12-01T00:00:00.000Z";
  const orders: Order[] = [
    {
      id: "ORD-01", status: "paid", archived: false,
      exportedAt: null, region: "north",
      customerTier: "standard", unitPriceVnd: 100_000,
      quantity: 2,
    },
    {
      id: "ORD-02", status: "pending", archived: false,
      exportedAt: null, region: "south",
      customerTier: "standard", unitPriceVnd: 60_000,
      quantity: 2,
    },
    {
      id: "ORD-03", status: "paid", archived: false,
      exportedAt: null, region: "south",
      customerTier: "gold", unitPriceVnd: 150_000,
      quantity: 2,
    },
    {
      id: "ORD-04", status: "paid", archived: true,
      exportedAt: null, region: "north",
      customerTier: "standard", unitPriceVnd: 75_000,
      quantity: 1,
    },
    {
      id: "ORD-05", status: "paid", archived: false,
      exportedAt: "2026-11-20T00:00:00.000Z", region: "north",
      customerTier: "standard", unitPriceVnd: 90_000,
      quantity: 1,
    },
  ];

  const summary = exportOrders(orders, timestamp);

  expect(summary).toEqual({
    rows: [
      {
        orderId: "ORD-01", region: "north",
        amountVnd: 200_000, exportedAt: timestamp,
      },
      {
        orderId: "ORD-03", region: "south",
        amountVnd: 285_000, exportedAt: timestamp,
      },
    ],
    totalRevenueVnd: 485_000,
    countByRegion: { north: 1, south: 1 },
  });

  expect(orders.map(o => o.exportedAt)).toEqual([
    timestamp,
    null,
    timestamp,
    null,
    "2026-11-20T00:00:00.000Z",
  ]);
  expect(orders.map(o => o.id)).toEqual([
    "ORD-01", "ORD-02", "ORD-03", "ORD-04", "ORD-05",
  ]);

  const second = exportOrders(orders, timestamp);
  expect(second).toEqual({
    rows: [],
    totalRevenueVnd: 0,
    countByRegion: { north: 0, south: 0 },
  });
});
```

Đoạn test dùng **Vitest**; giả định `exportOrders` và `Order` được export từ module `order-export.ts`. Các ví dụ code trong bài là những phiên bản đối chiếu, **không đặt các hàm trùng tên vào cùng một file**.

### 6.2. Kiểm tra ngưỡng và phép làm tròn

Không nên chỉ chọn những số cho ra giảm giá tròn tuyệt đối. Ví dụ đơn hạng `gold` có `unitPriceVnd = 19_999` và `quantity = 1`:

```text
subtotalVnd = 19_999
discountVnd = floor(19_999 × 0.05) = floor(999.95) = 999
amountVnd   = 19_999 − 999 = 19_000
```

Nếu refactor vô tình dùng `Math.round` thay `Math.floor`, số tiền thành **18.999đ**. Nếu tính giảm trên một cơ sở khác, lỗi cũng có thể chỉ lộ ở một vài trường hợp.

### 6.3. Test cùng một object xuất hiện hai lần

Một chi tiết ít thấy: danh sách input có thể chứa **hai tham chiếu đến cùng một object**.

```ts
it("một object lặp tham chiếu chỉ được xử lý một lần", () => {
  const repeated: Order = {
    id: "ORD-X", status: "paid", archived: false,
    exportedAt: null, region: "north",
    customerTier: "standard", unitPriceVnd: 80_000,
    quantity: 1,
  };
  const summary = exportOrders(
    [repeated, repeated],
    "2026-12-01T00:00:00.000Z"
  );

  expect(summary.rows.map(row => row.orderId)).toEqual(["ORD-X"]);
  expect(summary.totalRevenueVnd).toBe(80_000);
});
```

Vì bản gốc **đánh dấu sau khi xử lý phần tử đầu**, lần lặp thứ hai nhìn thấy `exportedAt !== null` và bỏ qua. Nếu thay bằng `orders.filter(isEligible).map(...)` trước khi cập nhật trạng thái, **cả hai vị trí sẽ vượt qua điều kiện lọc**. Đây là một ví dụ việc tách loop thành nhiều lần duyệt **có thể thay đổi hành vi**.

**Không suy ra tất cả đơn có cùng `id` phải bị gộp.** Hai object khác tham chiếu nhưng trùng ID có thể là dữ liệu lỗi cần xử lý theo hợp đồng riêng. Test ở đây chỉ ghi nhận **tính chất alias của chính cùng một object** trong phiên bản cũ.

## 7. Hướng refactor thứ nhất: giữ một vòng lặp, tách các quyết định

Nếu mục tiêu trước mắt là **làm loop dễ hiểu nhưng giữ thứ tự side effect**, lựa chọn nhỏ và dễ kiểm chứng là đưa phần **lọc** và **tính toán** vào các hàm có tên rõ, còn vòng lặp đảm nhận việc điều phối.

### 7.1. Các hàm thuần cho lọc và biến đổi

```ts
function isEligibleForExport(order: Readonly<Order>): boolean {
  return order.status === "paid"
    && !order.archived
    && order.exportedAt === null;
}

function calculateExportAmountVnd(order: Readonly<Order>): number {
  const subtotalVnd = order.unitPriceVnd * order.quantity;
  const discountVnd = order.customerTier === "gold"
    ? Math.floor(subtotalVnd * 0.05)
    : 0;
  return subtotalVnd - discountVnd;
}

function toExportRow(
  order: Readonly<Order>,
  amountVnd: number,
  timestamp: string
): ExportRow {
  return {
    orderId: order.id,
    region: order.region,
    amountVnd,
    exportedAt: timestamp,
  };
}
```

**Vai trò tách ra rõ ràng:** `isEligibleForExport` chỉ quyết định có chọn không; `calculateExportAmountVnd` chỉ tính giá; `toExportRow` chỉ tạo bản ghi. Chúng không ghi vào object nguồn hoặc global state.

### 7.2. Vòng lặp điều phối giữ nguyên thời điểm cập nhật

```ts
export function exportOrders(
  orders: Order[],
  timestamp: string
): ExportSummary {
  const rows: ExportRow[] = [];
  let totalRevenueVnd = 0;
  const countByRegion: Record<Region, number> = {
    north: 0, south: 0,
  };

  for (const order of orders) {
    if (!isEligibleForExport(order)) continue;

    const amountVnd = calculateExportAmountVnd(order);
    const row = toExportRow(order, amountVnd, timestamp);

    rows.push(row);
    totalRevenueVnd += amountVnd;
    countByRegion[order.region] += 1;

    // Side effect được giữ ở đúng vị trí của phiên bản cũ.
    order.exportedAt = timestamp;
  }

  return { rows, totalRevenueVnd, countByRegion };
}
```

Sau bước này:

- **Một lần duyệt** và **thứ tự input** vẫn được giữ.
- Không thêm/mất phần tử do bộ lọc chạy nhiều lần trên cùng mảng.
- Phép ghi `exportedAt` vẫn xảy ra **ngay sau khi tích lũy** mỗi phần tử hợp lệ.
- Một alias lặp trong input vẫn bị bỏ qua ở lượt sau theo đúng hành vi cũ.
- Mỗi helper có thể được test riêng bằng trường hợp biên; nhưng test toàn batch vẫn cần thiết vì loop có side effect.

Đây là dạng **Extract Function** và **đặt tên quyết định nghiệp vụ**. Không phải mọi loop chứa bốn hoạt động đều cần được tách thành bốn lượt duyệt. Một vòng lặp điều phối ngắn, dễ lần theo và có owner rõ có thể **là điểm dừng tốt**.

### 7.3. Những điều chưa được giải quyết bởi bước đầu

Hàm `exportOrders` vẫn vừa **tạo summary** vừa **đánh dấu source**. Một người đọc có thể kỳ vọng tính summary là thao tác chỉ đọc. Nếu vậy, cần cân nhắc đổi tên thể hiện side effect, tách pha chuẩn bị/commit hoặc thay workflow — nhưng đây là quyết định hợp đồng riêng.

Khi batch được ghi ra file hoặc qua API, việc “đã đánh dấu” không có nghĩa **bên ngoài thực sự đã nhận kết quả**. Extract Function không giải quyết transaction, retry, idempotency hoặc lỗi ghi file.

## 8. Hướng refactor thứ hai: tách thành các pha có mục tiêu rõ

Khi yêu cầu thật là **chuẩn bị dữ liệu mà không sửa input**, kiểm tra cả batch trước khi commit, hoặc dùng kết quả để hiển thị preview, ta có thể tách:

1. **Select:** chọn đơn hợp lệ.
2. **Map:** tạo cặp đối tượng nguồn và `ExportRow`.
3. **Reduce:** tính doanh thu và số lượng trên các row đã chọn.
4. **Commit/update:** thay đổi `exportedAt` ở **ranh giới được phê duyệt**.

Đây là một **lựa chọn thiết kế có thể đổi hành vi ở thời điểm lỗi hoặc khi source thay đổi**, không được gọi mặc nhiên là refactor bảo toàn toàn bộ ngữ nghĩa của vòng lặp cũ.

### 8.1. Tách pha lọc, có xét alias của cùng object

```ts
function selectEligibleOrders(orders: readonly Order[]): Order[] {
  const selected: Order[] = [];
  const seen = new Set<Order>();

  for (const order of orders) {
    if (!isEligibleForExport(order) || seen.has(order)) {
      continue;
    }
    seen.add(order);
    selected.push(order);
  }
  return selected;
}
```

`seen` bảo toàn một tính chất cụ thể của vòng lặp cũ: **cùng một object lặp trong input chỉ được chọn một lần trong batch**. `Set<Order>` so sánh theo **identity tham chiếu** chứ không gộp những order khác object cùng ID.

Nếu domain **đảm bảo input không bao giờ chứa alias lặp**, có thể bỏ `seen` và ghi rõ invariant ở boundary. Không nên giữ thêm bộ nhớ cho một trường hợp vô nghĩa **nếu đã có hợp đồng mạnh bảo đảm điều đó**.

### 8.2. Chuẩn bị row và summary không cập nhật source

```ts
type PlannedRow = Readonly<{
  sourceOrder: Order;
  row: ExportRow;
}>;

type ExportPlan = Readonly<{
  plannedRows: readonly PlannedRow[];
  summary: ExportSummary;
}>;

function prepareExportPlan(
  orders: readonly Order[],
  timestamp: string
): ExportPlan {
  const plannedRows: PlannedRow[] = selectEligibleOrders(orders).map(
    order => ({
      sourceOrder: order,
      row: toExportRow(
        order,
        calculateExportAmountVnd(order),
        timestamp
      ),
    })
  );

  const totals = plannedRows.reduce(
    (acc, planned) => {
      acc.totalRevenueVnd += planned.row.amountVnd;
      acc.countByRegion[planned.row.region] += 1;
      return acc;
    },
    {
      totalRevenueVnd: 0,
      countByRegion: { north: 0, south: 0 } as Record<Region, number>,
    }
  );

  return {
    plannedRows,
    summary: {
      rows: plannedRows.map(planned => planned.row),
      totalRevenueVnd: totals.totalRevenueVnd,
      countByRegion: totals.countByRegion,
    },
  };
}

function markPlannedOrders(
  plan: ExportPlan,
  timestamp: string
): void {
  for (const planned of plan.plannedRows) {
    planned.sourceOrder.exportedAt = timestamp;
  }
}
```

Pha chuẩn bị chỉ **đọc order** và tạo row/summary; nó thay đổi các accumulator **cục bộ** chứ không sửa `sourceOrder.exportedAt`. Pha cập nhật được **đặt tên và gọi tường minh**.

Tuy nhiên, `ExportPlan` vẫn giữ `sourceOrder` bằng **tham chiếu**. Nó không phải snapshot bất biến của trạng thái nguồn; nếu caller hoặc tiến trình khác đổi order sau khi lập plan, việc đánh dấu có thể không còn phù hợp với điều kiện ban đầu. Muốn bảo toàn giao dịch thật cần xem **version/locking, retry và idempotency** ở persistence layer.

### 8.3. Quan sát trước và sau cập nhật

```ts
const timestamp = "2026-12-01T00:00:00.000Z";
const order: Order = {
  id: "ORD-PLAN", status: "paid", archived: false,
  exportedAt: null, region: "north", customerTier: "standard",
  unitPriceVnd: 120_000, quantity: 1,
};

const plan = prepareExportPlan([order], timestamp);
console.log(plan.summary.totalRevenueVnd); // 120_000
console.log(order.exportedAt);             // null

markPlannedOrders(plan, timestamp);
console.log(order.exportedAt);             // timestamp
```

Việc tách này rất hữu ích nếu ứng dụng cần **preview**, kiểm tra dữ liệu hoặc gửi batch tới writer **trước khi đánh dấu đã xuất**. Nhưng thời điểm và điều kiện gọi `markPlannedOrders` phải được thiết kế theo nghiệp vụ; ví dụ không cam kết một thao tác ghi file và cập nhật DB có tính atomic.

### 8.4. Sự khác biệt về xử lý lỗi

Giả sử phần tử thứ ba có giá trị bất thường khiến mapper ném lỗi:

- **Bản loop một lượt:** hai đơn trước có thể đã được đánh dấu `exportedAt` trước khi lỗi xảy ra. Có **partial mutation**.
- **Bản chuẩn bị plan rồi commit:** lỗi trong khi lập plan xảy ra **trước thao tác đánh dấu**, nên các field `exportedAt` của batch chưa bị đổi bởi pha commit.

Đây có thể là **cải thiện rất đáng giá**, nhưng nó cũng là **thay đổi hành vi khi lỗi**. Nếu API/hệ thống khác dựa vào tính xử lý từng phần, phải thay hợp đồng và test có chủ đích, không chỉ nói “tách filter/map/reduce là tương đương”.

## 9. Những bẫy khi biến một loop thành nhiều lượt duyệt

### 9.1. Thứ tự xử lý và kết quả

`filter` và `map` giữ thứ tự tương đối của các phần tử được chọn trong mảng thông thường, nhưng **`sort` sẽ thay đổi thứ tự**, và `Set` hay `Map` có những quy tắc riêng. Nếu output yêu cầu giữ thứ tự input, phải ghi nó thành test.

Một loop có `break` khi gặp phần tử lỗi không tương đương với `filter` quét hết danh sách rồi mới `reduce`; phiên bản mới có thể đọc cả những phần tử mà code cũ không từng chạm tới.

### 9.2. Khi nào điều kiện lọc được đánh giá?

Trong loop gốc, `order.exportedAt` được cập nhật sau mỗi phần tử. Ở pipeline `orders.filter(isEligibleForExport).map(...)`, **mọi phần tử được lọc trước khi bất kỳ phần tử nào được đánh dấu**. Với cùng object được tham chiếu hai lần, kết quả khác như test ở mục 6.3.

Việc tách pha lọc còn thay thời điểm đọc các thuộc tính khác: nếu chúng có getter, proxy, hoặc một callback có side effect, không thể mặc định việc đọc sớm và đọc muộn là tương đương.

### 9.3. Dữ liệu bị mutate trong khi duyệt

```ts
const values = [1, 2, 3, 4];
for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1); // Thay chỉ số các phần tử phía sau.
  }
}
console.log(values); // [1, 3] — cả hai số chẵn đều được xóa.
```

Ở ví dụ, xóa phần tử `2` khiến `3` dịch sang vị trí 1; vòng lặp tăng `i` nên bỏ qua `3` (không sao vì `3` lẻ). Sau đó `4` vẫn được xét và bị xóa, nên kết quả là **[1, 3]**. Để thấy **lỗi bỏ sót thực sự**, hãy dùng chuỗi có **hai phần tử cần xóa liền nhau**:

```ts
const consecutive = [1, 2, 4, 5];
for (let i = 0; i < consecutive.length; i++) {
  if (consecutive[i] % 2 === 0) {
    consecutive.splice(i, 1);
  }
}
console.log(consecutive); // [1, 4, 5] — 4 bị bỏ sót.
```

**Khi dọn mã, tránh cả việc vừa thay đổi chính collection nguồn vừa thay đổi thuật toán duyệt.** Nếu nghiệp vụ muốn bỏ phần tử theo điều kiện, `filter` tạo một mảng kết quả mới, nhưng phải xác nhận alias của mảng gốc và hợp đồng sửa/không sửa input.

### 9.4. Giảm số lần duyệt chưa chắc giảm tổng chi phí

```ts
const selected = orders.filter(isEligibleForExport);
const rows = selected.map(order =>
  toExportRow(order, calculateExportAmountVnd(order), timestamp)
);
const totalRevenueVnd = rows.reduce(
  (sum, row) => sum + row.amountVnd,
  0
);
```

Đoạn trên nhìn rõ các giai đoạn, nhưng tạo ít nhất mảng `selected` và `rows`. Với `n` input và `k` phần tử được chọn, nó vẫn có độ phức tạp thời gian tuyến tính theo `n + k` nếu các phép toán bên trong là hằng số, nhưng **tăng số lần duyệt và bộ nhớ trung gian O(k)** so với cách tích lũy vào output trong một lượt. Trong nhiều use case đó là chi phí chấp nhận được; với dữ liệu cực lớn hoặc stream, nên cân nhắc giới hạn bộ nhớ và khả năng xử lý tăng dần.

**Đừng đánh đổi sự chính xác để “ngắn hơn một dòng”.** Một chuỗi toán tử collection không mặc nhiên dễ đọc hơn một vòng lặp for có trách nhiệm rõ.

### 9.5. Ngoại lệ và side effect trong mapper

`filter`, `map` và `reduce` cho Array thường gọi callback theo thứ tự chỉ định; nhưng nếu callback gọi API bên ngoài, sửa `order` hoặc ném lỗi, **một pipeline nhiều pha có thời điểm tác dụng phụ khác**. Đổi code phải xét mọi điều có thể quan sát: thứ tự ghi, log/audit, sự kiện, ngoại lệ và dữ liệu trả về.

## 10. Vòng lặp có `await` và I/O: đừng đổi ngữ nghĩa đồng thời ngoài ý muốn

Một loop tải dữ liệu và ghi trạng thái có thể đang xử lý **tuần tự**:

```ts
for (const order of orders) {
  if (!isEligibleForExport(order)) continue;
  const receipt = await loadReceipt(order.id);
  await writeReceipt(receipt);
  order.exportedAt = timestamp;
}
```

Ở ví dụ, từng phần tử lần lượt được tải và ghi trước khi đánh dấu. **Không tự động đổi** thành:

```ts
await Promise.all(
  orders.filter(isEligibleForExport).map(async order => {
    const receipt = await loadReceipt(order.id);
    await writeReceipt(receipt);
    order.exportedAt = timestamp;
  })
);
```

Hai đoạn **không tương đương về concurrency và failure**:

- `Promise.all` khởi động nhiều thao tác và cho phép chúng chồng lấn; thứ tự hoàn tất **không còn theo input**.
- Nếu một Promise reject, `Promise.all` reject, nhưng các thao tác khác **không tự động bị hủy**; chúng vẫn có thể ghi hoặc đánh dấu sau đó.
- Nếu nhiều order cùng phụ thuộc tài nguyên bên ngoài, có thể vượt rate limit hoặc gây lock contention.
- Các lời gọi có thể đọc chung object/global state; xen kẽ qua `await` làm lộ lỗi về alias hoặc scope.
- Với writer không idempotent, retry có thể tạo dữ liệu trùng dù dòng xuất từ mapper là đúng.

Không có nghĩa “luôn phải dùng for tuần tự”. Nếu nghiệp vụ cho phép xử lý song song, có thể dùng bounded concurrency, batching, queue hoặc worker thích hợp; **đó là quyết định về hợp đồng và vận hành** cần test, không phải thay đổi thẩm mỹ để loại loop.

### Ranh giới giao dịch và vấn đề đánh dấu

Nếu phải cập nhật DB chỉ sau khi ghi thành công, ranh giới logic có thể là:

```text
Chọn những đơn đủ điều kiện
  → chuẩn bị bản ghi/giá trị
  → ghi ra nơi nhận theo hợp đồng
  → xác nhận thành công
  → đánh dấu tại persistence layer với điều kiện version/idempotency
```

Thứ tự trên là **mô hình để thảo luận**. Với file, database và message broker khác nhau, không có mặc định một transaction ACID bao trùm tất cả. Có thể cần outbox, trạng thái trung gian, khóa optimistic hoặc cơ chế bù trừ. **Không biến phần tách vòng lặp thành cam kết exactly-once khi chưa chứng minh được**.

## 11. Khi nên giữ một lần duyệt và khi nên tách pha?

| Bối cảnh | Hướng thực dụng | Lý do |
| --- | --- | --- |
| Vòng lặp ngắn, logic chọn/tính có tên rõ, cập nhật theo từng phần tử là hợp đồng | **Giữ for**, Extract Function nhỏ | Dễ truy vết, giữ thứ tự và partial progress. |
| Cần tái sử dụng công thức lọc hoặc tính tiền ở nhiều nơi | **Tách predicate và mapper thuần** | Định nghĩa một nguồn sự thật, test độc lập. |
| Cần preview danh sách trước khi thay đổi nguồn | **Tách prepare khỏi commit** | Không mutate input trong pha chỉ đọc. |
| Cần validate **cả batch** trước khi ghi | **Tách pha chuẩn bị** có test lỗi | Tránh partial mutation do lỗi trong chuẩn bị; hợp đồng lỗi thay đổi có chủ đích. |
| Phải xử lý stream dữ liệu rất lớn | **Một lượt streaming** với helper rõ | Không lưu toàn bộ tập trung gian khi không cần. |
| Xử lý có I/O/side effect nhạy cảm theo thứ tự | **Giữ orchestration rõ và test integration** | Tránh đổi thứ tự, retry và ranh giới transaction. |
| Nhiều biến trạng thái chỉ tồn tại trong một loop quá dài | **Extract Function / Split Variable / Method Object theo lượt** tùy dữ liệu | Giảm rối mà không đưa biến cục bộ lên singleton thành Temporary Field. |
| Mỗi phần tử có workflow/domain command riêng | Tách **command có owner**, để loop gọi | Không giấu quy tắc cập nhật state trong utility chung. |

**Tác dụng của việc tách:** làm rõ “chọn cái gì”, “tính ra gì”, “tổng hợp thế nào”, và “ai được sửa trạng thái”. Giá trị không được đo chỉ bằng số dòng biến mất hoặc số phương thức mới sinh ra.

### Bẫy của một abstraction quá chung

```ts
function processAnything(
  items: unknown[],
  shouldSkip: (x: unknown) => boolean,
  transform: (x: unknown) => unknown,
  accumulate: (x: unknown) => void,
  mutate: (x: unknown) => void,
  mode: string
) {
  // Một engine chung nhưng trách nhiệm và điều kiện lỗi mơ hồ.
}
```

Đây là **API minh họa một abstraction đáng nghi**, không phải chương trình được khuyên dùng. Thay một loop rối bằng engine nhận nhiều callback và mode có thể chỉ **giấu** logic và làm khó truy lỗi. Nếu có nhu cầu thật về framework xử lý batch với nhiều consumer, cần định nghĩa contract cụ thể trước, không tạo “vạn năng” chỉ để xóa code trùng.

## 12. Phân tích bằng metric và bằng chứng thực tế

Một vài số liệu giúp chẩn đoán, nhưng không thay thế việc đọc đường thực thi:

| Tín hiệu | Dùng để hỏi gì? | Giới hạn |
| --- | --- | --- |
| **Số nhiệm vụ trong loop** | Có bao nhiêu điều kiện lọc, phép tính, accumulator và điểm ghi? | Không có ngưỡng tự động “≥ 4 là smell”. |
| **Số lần `continue`/`break`/`return`** | Có nhiều đường thoát khiến người đọc khó theo trạng thái không? | Một guard clause có thể làm loop rõ hơn. |
| **Số biến được cập nhật** | Có nhiều tổng/đếm phải giữ đồng bộ không? | Mutation trên biến local không nguy hiểm như ghi shared state. |
| **Số chỗ ghi object nguồn hoặc I/O** | Có nhiều side effect và owner khác nhau không? | Một tác dụng phụ cũng có thể quan trọng nếu làm sai transaction. |
| **Cyclomatic complexity** | Nhánh và đường điều kiện có khó test không? | Số thấp không chứng minh không có alias/race. |
| **Lịch sử bug và diff** | Các lần sửa filter có làm sai total hoặc trạng thái không? | Cần xem nguyên nhân; một commit lớn không tự chứng minh smell. |
| **Coverage và test mutation** | Test có phân biệt các nhánh và kiểm tra side effect không? | Coverage cao không chắc có assertion đúng. |
| **Profile dữ liệu lớn** | Tách pha có gây chi phí bộ nhớ hoặc latency không? | Không tối ưu trước khi xác minh đường chạy nhạy cảm. |

Ví dụ, một loop có đúng ba dòng nhưng gọi `sendPayment` trong callback có thể có rủi ro vận hành rất lớn. Một loop 30 dòng cập nhật nhiều accumulator local có thể dễ review nếu cấu trúc rõ và test đủ.

## 13. Quy trình review một vòng lặp đa trách nhiệm

```mermaid
flowchart TD
    A["Thấy vòng lặp vừa lọc, map, reduce, mutate"] --> B["Viết hợp đồng input/output và state"]
    B --> C["Đánh dấu mọi read/write và đường continue/break"]
    C --> D["Viết test thứ tự, biên, alias, lỗi và lần gọi lại"]
    D --> E{"Side effect phải giữ theo từng phần tử?"}
    E -- "Có" --> F["Giữ for + tách predicate/mapper thuần"]
    E -- "Không hoặc cần preview" --> G["Xem xét select → map → aggregate → commit"]
    F --> H["So sánh hành vi và diff"]
    G --> I["Xác minh hợp đồng mới về lỗi, mutation, transaction"]
    I --> H
    H --> J{"Test và các hợp đồng đều đạt?"}
    J -- "Chưa" --> K["Điều tra khác biệt và sửa phạm vi hẹp"]
    K --> B
    J -- "Đạt" --> L["Đánh giá chi phí, dừng khi đủ rõ"]
```

### Các bước thao tác

1. **Viết một câu mô tả mục đích của loop.** Nếu câu phải dùng nhiều động từ khác nhau, tách ra các bước để phân tích.
2. **Xác định tập phần tử được chọn.** Ghi rõ trường hợp `null`, trạng thái, thứ tự và mọi điều kiện bỏ qua.
3. **Vẽ read/write.** Phân biệt output cục bộ với mutation input, DB hoặc event.
4. **Ghi các bất biến.** Tổng trên những row nào, số đếm có trùng, thứ tự có được giữ, batch lỗi thì trạng thái nào đã thay đổi?
5. **Viết test characterization.** Bao gồm công thức, điều kiện biên, thứ tự, lời gọi lặp, alias chung và lỗi nếu cần.
6. **Chọn bước nhỏ nhất.** Có thể chỉ Extract Function cho điều kiện và mapper; không bắt buộc chia loop thành nhiều lượt.
7. **Nếu tách pha**, phân tích rõ chỗ thay đổi thời điểm đánh giá và cập nhật; xem xét concurrency, transaction, partial failure.
8. **Chạy typecheck/test/integration theo mức rủi ro và đọc diff.** Xác nhận không vô tình đổi `>=`, `Math.floor`, thứ tự input, tên trường, hoặc thời điểm cập nhật.
9. **Đánh giá lại độ phức tạp.** Nếu pipeline làm tăng bộ nhớ hoặc logic bị phân tán quá nhiều, một vòng lặp được đặt tên tốt có thể là lựa chọn hợp lý hơn.
10. **Dừng khi đủ.** Không mở rộng sang viết lại toàn bộ hệ thống xử lý batch nếu mục tiêu chỉ là làm rõ một vòng lặp có rủi ro.

## 14. Những lỗi thường gặp khi “làm sạch” loop

**Biến mọi `for` thành `filter().map().reduce()` không kiểm tra hành vi.** Pha lọc chạy sớm hơn pha đánh dấu, làm khác kết quả với alias lặp hoặc state có thể thay đổi.

**Tính tổng trên tập khác với tập được xuất.** Một thay đổi thứ tự `continue` và `total +=` có thể cộng cả đơn bị loại.

**Tách mà làm mất thứ tự.** Đưa qua `sort` hoặc xử lý `Promise.all` khiến row/event không còn theo thứ tự input.

**Đổi `Math.floor` hoặc điều kiện so ngưỡng trong lúc tách.** Đây là thay đổi chính sách có thể làm lệch tiền, không phải refactoring thuần.

**Đổi hành vi khi lỗi mà không viết lại contract.** Chuẩn bị toàn batch trước khi commit có thể tránh partial update, nhưng không tương đương với xử lý từng phần tử đến khi lỗi.

**Cho mapper âm thầm mutate input.** Hàm tên `toExportRow` nên tạo row; nếu nó còn gán `order.exportedAt`, phần side effect vẫn bị giấu.

**Đưa accumulator lên field của singleton.** Việc muốn dùng nhiều helper không phải lý do giữ `currentTotal` và `currentRows` trên service dùng chung; có thể sinh thêm *Temporary Field*, *Global Data* hoặc race.

**Tái sử dụng object summary giữa các lần gọi.** Một lượt xuất mới cần các accumulator được khởi tạo đúng phạm vi; nếu dùng chung mảng/Map, số tiền có thể rò giữa batch.

**Giả định readonly nghĩa là không có mutation runtime.** TypeScript `Readonly` không deep-freeze. Một alias vẫn có thể sửa object nếu contract/ownership không kiểm soát.

**Lọc rồi ghi DB không có idempotency.** Nếu retry sau timeout, một đơn có thể được ghi hoặc phát event hai lần. Đây là hợp đồng nghiệp vụ/phân tán, không thể giải bằng `reduce`.

**Tách nhiều pha khi dữ liệu quá lớn mà chưa đo chi phí.** Bộ nhớ cho mảng trung gian và khả năng streaming có thể quan trọng; tối ưu cần dựa trên số liệu thực.

**Xóa loop có chủ ý về performance chỉ vì dài.** Nếu đường nóng đã được đo và có test rõ, hãy ưu tiên đặt tên helper, chú thích bất biến quan trọng hoặc test trước khi thay cấu trúc.

## 15. Bài tập: cảnh báo tồn kho vừa lọc, tổng hợp và đánh dấu

Xem một hàm tạo danh sách đề xuất cảnh báo tồn kho:

```ts
type Warehouse = "hn" | "hcm";

type StockItem = {
  sku: string;
  warehouse: Warehouse;
  stock: number;
  reorderPoint: number;
  muted: boolean;
  lastAlertedAt: string | null;
};

type StockAlert = Readonly<{
  sku: string;
  warehouse: Warehouse;
  missingUnits: number;
}>;

type StockAlertBatch = Readonly<{
  alerts: readonly StockAlert[];
  totalMissingUnits: number;
  alertCountByWarehouse: Readonly<Record<Warehouse, number>>;
}>;

function buildStockAlerts(
  items: StockItem[],
  timestamp: string
): StockAlertBatch {
  const alerts: StockAlert[] = [];
  let totalMissingUnits = 0;
  const alertCountByWarehouse: Record<Warehouse, number> = {
    hn: 0, hcm: 0,
  };

  for (const item of items) {
    if (
      item.stock >= item.reorderPoint
      || item.muted
      || item.lastAlertedAt !== null
    ) continue;

    const missingUnits = item.reorderPoint - item.stock;
    alerts.push({
      sku: item.sku,
      warehouse: item.warehouse,
      missingUnits,
    });
    totalMissingUnits += missingUnits;
    alertCountByWarehouse[item.warehouse] += 1;
    item.lastAlertedAt = timestamp;
  }

  return { alerts, totalMissingUnits, alertCountByWarehouse };
}
```

Giả định: tồn kho và ngưỡng đặt hàng lại là số nguyên không âm; `lastAlertedAt` dùng để tránh sinh lại cùng cảnh báo khi gọi tiếp, chứ ví dụ **chưa thực hiện gửi thông báo thật**.

### Câu hỏi

1. Đánh dấu bốn trách nhiệm **lọc, biến đổi, tích lũy, cập nhật trạng thái**. Các biến nào là local, biến nào thuộc object do caller sở hữu?
2. Nếu `stock === reorderPoint`, mặt hàng có tạo cảnh báo không? Chuyển `>=` thành `>` có phải refactoring bảo toàn hành vi không?
3. Với input gồm:
   - `SKU-A`, `hn`, `stock=3`, `reorderPoint=5`, không muted, chưa cảnh báo;
   - `SKU-B`, `hcm`, `stock=5`, `reorderPoint=5`, chưa cảnh báo;
   - `SKU-C`, `hcm`, `stock=1`, `reorderPoint=4`, `muted=true`;
   - `SKU-D`, `hn`, `stock=2`, `reorderPoint=6`, `lastAlertedAt` đã có giá trị.

   Kết quả `alerts`, `totalMissingUnits`, `alertCountByWarehouse` là gì?
4. Đề xuất cách Extract Function **không đổi thứ tự đánh dấu**, rồi mô tả trường hợp phải tách hẳn giai đoạn tạo cảnh báo và gửi thông báo.
5. Nếu cùng một instance `StockItem` có hai lần xuất hiện trong `items`, chuyện gì xảy ra với loop hiện tại? Vì sao pipeline `items.filter(...).map(...)` có thể đổi kết quả?
6. Nếu gửi cảnh báo qua HTTP bị timeout, **đánh dấu `lastAlertedAt` ở thời điểm nào** mới đúng? Có thể tự trả lời chỉ dựa vào cú pháp loop không?

### Hướng giải

**Câu 1:** `if (...) continue` lọc; phép trừ `reorderPoint - stock` và tạo `StockAlert` biến đổi; `alerts.push`, `totalMissingUnits +=` và `alertCountByWarehouse[...]++` tích lũy ở dữ liệu local; `item.lastAlertedAt = timestamp` sửa object nguồn.

**Câu 2:** Không có cảnh báo vì `stock >= reorderPoint` là `true`. Thay `>=` thành `>` sẽ khiến mặt hàng **đúng bằng ngưỡng** được chọn, tức thay đổi hợp đồng.

**Câu 3:** Chỉ `SKU-A` đủ điều kiện, với `missingUnits = 5 - 3 = 2`. Kết quả:

```ts
{
  alerts: [{ sku: "SKU-A", warehouse: "hn", missingUnits: 2 }],
  totalMissingUnits: 2,
  alertCountByWarehouse: { hn: 1, hcm: 0 },
}
```

Chỉ `SKU-A.lastAlertedAt` được đặt bằng `timestamp`; các item còn lại giữ giá trị ban đầu. Nếu chạy lại ngay trên cùng object, `SKU-A` không còn đủ điều kiện.

**Câu 4:** Có thể tách:

```ts
function needsStockAlert(item: Readonly<StockItem>): boolean {
  return item.stock < item.reorderPoint
    && !item.muted
    && item.lastAlertedAt === null;
}

function makeStockAlert(item: Readonly<StockItem>): StockAlert {
  return {
    sku: item.sku,
    warehouse: item.warehouse,
    missingUnits: item.reorderPoint - item.stock,
  };
}
```

Sau đó vẫn dùng một `for...of`: kiểm tra `needsStockAlert`, tạo `makeStockAlert`, cộng tổng/đếm, **cuối cùng** đánh dấu `lastAlertedAt`. Điều này giảm logic nhúng mà giữ thứ tự quan sát được. Nếu việc thông báo thật phải thành công mới được đánh dấu, cần tách **prepare → send → confirm**, có hợp đồng lỗi, retry và idempotency.

**Câu 5:** Lần đầu đánh dấu object, lần thứ hai thấy `lastAlertedAt !== null` nên bỏ qua. Một pipeline lọc toàn bộ trước khi đánh dấu sẽ chọn cả hai vị trí của cùng reference, làm đếm hoặc gửi lặp. Nếu có invariant input không trùng object, cần ghi và kiểm tra invariant đó; không ngầm dựa vào nó.

**Câu 6:** Phụ thuộc **hợp đồng nghiệp vụ và kỹ thuật gửi**. Đánh dấu trước khi gửi có thể làm mất cảnh báo khi gửi thất bại; đánh dấu sau khi gửi có thể vẫn gửi trùng nếu timeout xảy ra sau khi hệ thống đích đã xử lý nhưng client chưa nhận xác nhận. Cần xem trạng thái gửi, cơ chế retry, idempotency key, outbox hay giao dịch phù hợp; không đủ để giải chỉ bằng thay vị trí một câu lệnh.

## 16. Checklist review vòng lặp nhiều trách nhiệm

1. **Đã viết rõ mục đích của vòng lặp?** Có thể gọi tên mỗi thao tác filter, transform, accumulate và state update?
2. **Điều kiện eligibility có đúng phạm vi?** Các nhánh `continue`, `break`, `return` có được hiểu và test?
3. **Các accumulator có cùng tập đầu vào?** Có cộng/đếm trước khi lọc hoặc sau khi cập nhật trạng thái không?
4. **Công thức biến đổi có hợp đồng rõ?** Đơn vị, thứ tự tính, ngưỡng, làm tròn và dữ liệu thiếu?
5. **Có mutation vượt ra ngoài output cục bộ không?** Object nguồn, alias, cache, database, event?
6. **Ai sở hữu thao tác ghi và thời điểm ghi?** Trước/sau I/O, sau validation hay sau commit?
7. **Thứ tự output có phải hợp đồng không?** Tách pha có sort, dừng sớm hoặc xử lý đồng thời làm thay đổi nó?
8. **Các phần tử có thể trỏ cùng object không?** Có xử lý đúng alias lặp và ID trùng theo domain?
9. **Khi ngoại lệ xảy ra ở phần tử thứ k, phần tử trước đã bị cập nhật chưa?** Tách pha có đổi ngữ nghĩa partial failure?
10. **Có `await` hoặc callback làm thay đổi thời điểm đọc/ghi không?** `Promise.all` có làm đổi concurrency hay retry?
11. **Có test cho output và side effect không?** Lọc, số tiền, bộ đếm, thứ tự, nguồn bị mutate và lần gọi lại?
12. **Lựa chọn refactor nhỏ nhất là gì?** Giữ for với helper thuần, hay có nhu cầu thật để tách select/map/aggregate/commit?
13. **Chi phí nhiều lần duyệt có phù hợp quy mô dữ liệu?** Có yêu cầu streaming hoặc memory limit đã được đo?
14. **Có làm phát sinh abstraction vô ích không?** Một utility tổng quát có thể khó hiểu hơn loop đã được đặt tên tốt.
15. **Public contract và lỗi có được giữ hoặc thay đổi có chủ đích không?** Không gọi mọi thay đổi thời điểm ghi là refactoring thuần.
16. **Đã có điều kiện dừng chưa?** Vòng lặp đã đủ rõ, test được và trách nhiệm cập nhật state được sở hữu hay chưa?

**Kết luận:** Một vòng lặp lọc, biến đổi, tích lũy và cập nhật trạng thái không nhất thiết sai; vấn đề phát sinh khi **điều kiện chọn, kết quả tổng hợp và tác dụng phụ phụ thuộc nhau nhưng không được diễn đạt rõ**. Hãy quan sát từng đường đọc/ghi, xác định các bất biến và kiểm thử cả output lẫn state. **Giữ một lượt duyệt với helper thuần** khi cần bảo toàn thứ tự và side effect; **tách các pha** khi cần preview, kiểm tra toàn batch hoặc thay ranh giới commit có chủ đích. Chất lượng refactoring được đo bằng **tính đúng đắn, trách nhiệm rõ và rủi ro kiểm soát được**, không phải số vòng lặp hay số dòng đã xóa.
