# Lựa chọn phép xử lý tập hợp hoặc chuỗi biến đổi khi giúp diễn đạt rõ hơn

Một vòng lặp có thể thực hiện đúng nhưng khó đọc vì cùng lúc **lọc phần tử, tính giá trị, gom nhóm, kiểm tra điều kiện, thay đổi trạng thái và sắp xếp kết quả**. Người bảo trì phải theo dõi nhiều biến tạm, nhiều nhánh `continue` và một bộ tích lũy được cập nhật theo những cách khác nhau. Đây là một biểu hiện của **Confusing Loops** (*vòng lặp khó hiểu*).

Các phép xử lý tập hợp như `filter`, `map`, `reduce`, `find`, `some`, `every` và `flatMap` có thể làm ý định rõ hơn: *chọn những gì*, *biến đổi thành gì*, *gộp ra sao*. Tuy nhiên, một chuỗi gọi hàm dài, có tác dụng phụ hoặc tạo nhiều mảng trung gian đôi khi còn khó hiểu hơn một vòng `for...of` có tên biến tốt.

Bài học thuộc chương **Vòng lặp khó hiểu** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Trọng tâm ở đây là:

> **Chọn phép xử lý tập hợp hoặc chuỗi biến đổi khi nó bộc lộ rõ các bước nghiệp vụ, bảo toàn hành vi và giảm công sức đọc; giữ vòng lặp tường minh khi nó diễn đạt thuật toán, thứ tự, dừng sớm hoặc mutation cục bộ tốt hơn.**

Không có yêu cầu "mọi vòng lặp phải được thay bằng functional programming". Mục tiêu là giảm **chi phí nhận thức và rủi ro bảo trì**, không tối thiểu hóa số từ khóa `for`.

## 1. Khi nào một vòng lặp trở nên khó hiểu?

**Confusing Loop** không chỉ có nghĩa vòng lặp nhiều dòng. Vấn đề thường nằm ở việc **người đọc khó xác định bất biến, mục đích và tác dụng phụ của mỗi lần lặp**.

Các dấu hiệu thường gặp:

- **Nhiều trách nhiệm cùng lúc:** một vòng vừa lọc trạng thái đơn, vừa tính tiền, vừa cập nhật cache và gửi thông báo.
- **Nhiều biến tích lũy phụ thuộc nhau:** `count`, `total`, `lastIndex`, `currentGroup`, `shouldStop` thay đổi ở nhiều nhánh.
- **Nhánh lồng sâu hoặc `continue`/`break` khó theo dõi:** phải mô phỏng từng đường đi mới biết phần tử nào được xử lý.
- **Mutation dữ liệu bên ngoài:** vòng lặp được đặt tên như truy vấn nhưng lại sửa mảng đầu vào, object của caller hoặc trạng thái dùng chung.
- **Biến chỉ số không thực sự cần thiết:** dùng `for (let i = 0; ...)` chỉ để lấy từng phần tử, trong khi không cần vị trí.
- **Phép biến đổi lặp lại ở nhiều nơi:** mỗi service tự lọc, map và kiểm tra cùng một chính sách, dễ tạo Duplicate Code.
- **Điều kiện dừng không rõ:** nhiều tầng vòng lặp và một cờ được set để mô phỏng `break` từ vòng ngoài.

Một vòng lặp dài nhưng gồm các bước có tên và điều kiện rõ ràng **chưa chắc là smell**. Ngược lại, một `reduce` chỉ ba dòng nhưng tích lũy object phức tạp, mutate nhiều trường và gọi I/O có thể khó hiểu hơn nhiều.

### 1.1. Những câu hỏi chẩn đoán quan trọng

Khi đọc một vòng lặp, hãy thử trả lời bằng một câu cho mỗi câu hỏi:

1. **Tập đầu vào** là gì? Thứ tự phần tử có ý nghĩa không?
2. Vòng lặp **lọc**, **biến đổi**, **gom nhóm**, **tìm**, **kiểm tra điều kiện** hay **thực thi tác dụng phụ**?
3. Có cần **duyệt hết**, hay phải dừng ngay khi tìm thấy kết quả?
4. Có trạng thái nào bị **thay đổi ngoài phạm vi vòng lặp** không?
5. Các phép toán có **tác dụng phụ, ngoại lệ hoặc bất đồng bộ** không?
6. Độ phức tạp thời gian/bộ nhớ có ràng buộc thật không?
7. Nếu tách thành nhiều bước, người đọc có thấy rõ **ý định nghiệp vụ** hơn không?

Nếu phải đọc toàn bộ vòng lặp mới biết nó có nhiệm vụ "tính tổng doanh thu đã thanh toán theo vùng", việc đặt tên và tách các bước có thể mang lại giá trị lớn.

## 2. Chọn đúng phép xử lý tập hợp theo câu hỏi nghiệp vụ

| Mục đích | Phép xử lý thường phù hợp | Kết quả | Điều cần lưu ý |
| --- | --- | --- | --- |
| Chọn phần tử thỏa điều kiện | `filter(predicate)` | Mảng các phần tử được giữ lại | Duyệt qua các phần tử; không dừng ở phần tử đầu tiên |
| Biến mỗi phần tử thành giá trị khác | `map(transform)` | Mảng kết quả có phần tử tương ứng | Tránh mutate object nguồn nếu hợp đồng không cho phép |
| Tính tổng, gộp trạng thái | `reduce(reducer, initial)` | Một giá trị tích lũy | Accumulator phức tạp có thể làm code khó hiểu |
| Tìm phần tử đầu tiên | `find(predicate)` | Phần tử hoặc `undefined` | Dừng ở phần tử khớp đầu tiên |
| Kiểm tra có ít nhất một phần tử | `some(predicate)` | Boolean | Dừng sớm khi gặp `true` |
| Kiểm tra mọi phần tử đều đạt | `every(predicate)` | Boolean | Dừng sớm khi gặp `false` |
| Biến mỗi phần tử thành 0, 1 hoặc nhiều phần tử | `flatMap(transform)` | Mảng đã nối một cấp | Không tự làm phẳng mọi độ sâu |
| Sắp xếp | `sort(compare)` hoặc `toSorted(compare)` khi môi trường hỗ trợ | Mảng có thứ tự mới | `sort` **sửa mảng tại chỗ**; thứ tự và tie-break là hợp đồng |
| Gom nhóm hoặc lập chỉ mục | `Map`, vòng lặp có accumulator đặt tên, hoặc API group phù hợp | Nhóm/key → dữ liệu | Không nhất thiết dùng `reduce` cho mọi dạng nhóm |
| Dừng có điều kiện, xử lý trạng thái/async tuần tự | `for...of` / vòng lặp tường minh | Tùy thuật toán | Có thể rõ hơn chain và kiểm soát side effect tốt hơn |

Đây là **gợi ý thiết kế**, không phải bảng thay thế cú pháp một-một. Ví dụ `find` chỉ đúng nếu ta cần **phần tử đầu tiên theo thứ tự đầu vào**; khi cần phần tử có ưu tiên cao nhất, phải xác định tiêu chí khác.

### 2.1. Phân biệt "dữ liệu" với "hành động"

Một chuỗi `filter(...).map(...)` thường hợp khi mỗi bước **mô tả phép biến đổi dữ liệu**. Nếu vòng lặp thực sự cần **gửi từng thông điệp, cập nhật giao dịch hoặc chờ network**, nó có thể là một **workflow** hơn là một phép biến đổi tập hợp. Khi ấy, `for...of` cùng tên bước rõ và cơ chế xử lý lỗi có thể dễ hiểu hơn.

Không nên viết:

~~~ts
// Anti-pattern: dùng map chỉ để thực hiện side effect.
orders.map((order) => {
  audit(order);
  return undefined;
});
~~~

Nếu cần thao tác tuần tự và có tác dụng phụ, một vòng lặp có thể diễn đạt đúng hơn:

~~~ts
for (const order of orders) {
  audit(order);
}
~~~

Ở đây `orders` và `audit` chỉ minh họa cho một tập và một hàm đồng bộ đã được định nghĩa trong use case. Nếu `audit` bất đồng bộ, cần `await` và chính sách lỗi thích hợp — không chỉ thay `map` bằng `forEach`.

## 3. Ví dụ xuyên suốt: báo cáo doanh thu đã thanh toán theo vùng

Giả sử một hệ thống cần lập báo cáo doanh thu từ đơn hàng. Quy tắc minh họa:

- **Chỉ tính đơn có `status === "paid"`**; đơn `pending` và `refunded` bị loại.
- Thành tiền mỗi dòng là `unitPriceCents × quantity`.
- Tổng mỗi đơn bằng tổng các dòng; tổng mỗi vùng bằng tổng của các đơn đã thanh toán tại vùng đó.
- **Vùng có đơn paid nhưng giỏ rỗng vẫn xuất hiện với tổng 0** trong báo cáo minh họa.
- Kết quả được **sắp xếp tổng giảm dần**, nếu bằng nhau thì theo mã vùng tăng dần.
- Tiền được biểu diễn bằng **cent**, đầu vào đã được validate tại boundary: số lượng là số nguyên dương, đơn giá không âm, và mọi phép cộng/nhân liên quan nằm trong miền số nguyên an toàn của JavaScript.

Đây là ví dụ **báo cáo đơn giản**, chưa xét hoàn tiền từng phần, thuế, tỷ giá, phí vận chuyển, khoản đã chốt lịch sử hay điều chỉnh kế toán. Khi các quy tắc ấy xuất hiện, phải xác định nguồn dữ liệu đúng và chính sách ghi nhận doanh thu trước khi refactor.

### 3.1. Kiểu dữ liệu dùng chung

~~~ts
// revenue-types.ts
export type Region = "north" | "central" | "south";
export type OrderStatus = "paid" | "pending" | "refunded";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type Order = Readonly<{
  id: string;
  region: Region;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

export type RevenueRow = Readonly<{
  region: Region;
  totalCents: number;
}>;
~~~

Các kiểu này xác định **hình dạng dữ liệu ở compile time**, không thay thế kiểm tra runtime nếu input đến từ JSON hay nguồn không đáng tin. Trong phần ví dụ báo cáo, việc validate đầu vào được giả định đã thực hiện tại boundary để tránh làm lẫn mục đích xử lý tập hợp với mục đích kiểm tra dữ liệu.

### 3.2. Trước: một vòng lặp thực hiện nhiều việc

~~~ts
// revenue-before.ts
import {
  type Order,
  type Region,
  type RevenueRow,
} from "./revenue-types";

export function revenueByRegionBefore(
  orders: readonly Order[]
): RevenueRow[] {
  const totals = new Map<Region, number>();

  for (const order of orders) {
    if (order.status !== "paid") {
      continue;
    }

    let orderSubtotalCents = 0;
    for (const line of order.lines) {
      orderSubtotalCents +=
        line.unitPriceCents * line.quantity;
    }

    const currentCents = totals.get(order.region) ?? 0;
    totals.set(
      order.region,
      currentCents + orderSubtotalCents
    );
  }

  const rows: RevenueRow[] = [];
  for (const [region, totalCents] of totals) {
    rows.push({ region, totalCents });
  }

  rows.sort(
    (a, b) =>
      b.totalCents - a.totalCents ||
      a.region.localeCompare(b.region)
  );
  return rows;
}
~~~

Hàm này không sai; vòng lặp dùng `Map` và các biến tích lũy có tên tương đối rõ. Tuy nhiên, để hiểu công việc, người đọc vẫn phải nhìn lần lượt **lọc đơn**, **tính subtotal**, **gom nhóm**, **đổi Map thành array** và **sắp xếp**. Khi các điều kiện tính doanh thu trở nên phức tạp hơn, các trách nhiệm ấy có nguy cơ chen vào cùng một khối.

**Tín hiệu đáng cải thiện:** ta có thể mô tả nhiều phần bằng các bước với tên nghiệp vụ rõ, và giữ vòng lặp ở phần gom nhóm nếu nó vẫn là cách dễ hiểu nhất.

## 4. Sau: pipeline ngắn, kết hợp vòng lặp có mục đích

Không cần viết toàn bộ hàm bằng `reduce`. Ta chọn:

1. `filter` để chọn những đơn đã thanh toán.
2. `map` để biến mỗi đơn thành một khoản doanh thu theo vùng.
3. `for...of` với `Map` để **gom nhóm** có kiểm soát.
4. `Array.from` để biến các nhóm thành dòng báo cáo.
5. `sort` trên **mảng mới được tạo**, nên không sửa dữ liệu đầu vào.

~~~ts
// revenue.ts
import {
  type Order,
  type OrderLine,
  type Region,
  type RevenueRow,
} from "./revenue-types";

function subtotalCents(lines: readonly OrderLine[]): number {
  return lines.reduce(
    (sum, line) =>
      sum + line.unitPriceCents * line.quantity,
    0
  );
}

function isPaid(order: Order): boolean {
  return order.status === "paid";
}

export function revenueByRegion(
  orders: readonly Order[]
): RevenueRow[] {
  const paidAmounts = orders
    .filter(isPaid)
    .map((order) => ({
      region: order.region,
      amountCents: subtotalCents(order.lines),
    }));

  const totals = new Map<Region, number>();
  for (const { region, amountCents } of paidAmounts) {
    totals.set(
      region,
      (totals.get(region) ?? 0) + amountCents
    );
  }

  return Array.from(
    totals,
    ([region, totalCents]): RevenueRow => ({
      region,
      totalCents,
    })
  ).sort(
    (a, b) =>
      b.totalCents - a.totalCents ||
      a.region.localeCompare(b.region)
  );
}
~~~

### 4.1. Vì sao ví dụ cố ý giữ `for...of`?

Một `reduce` để gom nhóm vào `Map` cũng làm được, nhưng phải quyết định có mutate accumulator hay liên tục tạo Map mới. Câu:

~~~ts
const totals = new Map<Region, number>();
for (const { region, amountCents } of paidAmounts) {
  totals.set(
    region,
    (totals.get(region) ?? 0) + amountCents
  );
}
~~~

diễn đạt rất trực tiếp **"cộng số tiền vào nhóm vùng tương ứng"**. `totals` chỉ là trạng thái **cục bộ** của hàm, không bị trả thẳng cho caller; mutation của Map tại đây là **có chủ sở hữu và có giới hạn**. Không cần chống mutation bằng mọi giá.

### 4.2. Pipeline giúp gì cho việc bảo trì?

| Câu hỏi khi đọc | Trước | Sau |
| --- | --- | --- |
| Những đơn nào được tính? | Nhìn nhánh `continue` trong vòng lặp | `filter(isPaid)` |
| Tiền của một đơn được tính ra sao? | Đọc vòng lặp con và biến tổng | `subtotalCents(order.lines)` |
| Dữ liệu trung gian có ý nghĩa gì? | Biến `orderSubtotalCents` sống bên trong loop | `paidAmounts`: từng khoản đã thanh toán |
| Gom theo vùng thế nào? | Xen trong vòng lặp duyệt đơn | Một đoạn riêng với `Map` |
| Định dạng kết quả ở đâu? | Vòng lặp tạo `rows` cuối hàm | `Array.from(...)` tạo dòng báo cáo |
| Thứ tự kết quả được bảo đảm ở đâu? | `rows.sort` | `sort` cuối pipeline |

Tính rõ ràng đến từ **ranh giới giữa các bước và tên gọi**. Nó không đến từ việc xóa hết vòng lặp. Với input lớn hoặc hot path, bản trước ít tạo mảng trung gian hơn và có thể vẫn là lựa chọn tốt hơn; cần cân nhắc bằng chứng hiệu năng ở mục 11.

### 4.3. Sơ đồ các bước biến đổi

~~~mermaid
flowchart LR
    A["Danh sách Order"] --> B["filter: chỉ đơn paid"]
    B --> C["map: region + subtotalCents"]
    C --> D["for...of + Map: cộng doanh thu theo vùng"]
    D --> E["Array.from: RevenueRow[]"]
    E --> F["sort: tổng giảm dần, vùng tăng dần"]
    F --> G["Báo cáo"]
~~~

Mỗi ô là một bước **có mục đích tách biệt**. Nếu sau này muốn đổi chính sách "đơn nào được tính doanh thu", ta biết bước lọc; nếu muốn đổi cách sắp xếp, ta biết bước cuối. Đó là ích lợi thực tế khi diễn đạt bằng chuỗi biến đổi có giới hạn.

## 5. Kiểm chứng hành vi trước và sau bằng test

Refactoring một vòng lặp có thể làm thay đổi **thứ tự phần tử, điều kiện lọc, cách xử lý danh sách rỗng, số lần gọi callback hoặc vị trí làm tròn**. Vì vậy cần một lưới test có kỳ vọng nghiệp vụ độc lập trước khi chuyển.

### 5.1. Test Vitest cho pipeline sau refactor

Ví dụ với `revenue.ts` và `revenue-types.ts` ở trên:

~~~ts
// revenue.test.ts
import { describe, expect, it } from "vitest";
import { revenueByRegion } from "./revenue";
import { type Order } from "./revenue-types";

const orders: Order[] = [
  {
    id: "p-1",
    region: "north",
    status: "paid",
    lines: [
      { unitPriceCents: 1_500, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  },
  {
    id: "p-2",
    region: "south",
    status: "paid",
    lines: [{ unitPriceCents: 2_500, quantity: 1 }],
  },
  {
    id: "not-paid",
    region: "south",
    status: "pending",
    lines: [{ unitPriceCents: 99_999, quantity: 1 }],
  },
  {
    id: "refunded",
    region: "north",
    status: "refunded",
    lines: [{ unitPriceCents: 99_999, quantity: 1 }],
  },
  {
    id: "p-3",
    region: "north",
    status: "paid",
    lines: [{ unitPriceCents: 600, quantity: 2 }],
  },
  {
    id: "p-empty",
    region: "central",
    status: "paid",
    lines: [],
  },
];

describe("revenueByRegion", () => {
  it("chỉ tính paid, cộng dòng và gom đúng vùng", () => {
    expect(revenueByRegion(orders)).toEqual([
      { region: "north", totalCents: 4_700 },
      { region: "south", totalCents: 2_500 },
      { region: "central", totalCents: 0 },
    ]);
  });

  it("giỏ rỗng và danh sách rỗng có semantics rõ", () => {
    expect(revenueByRegion([])).toEqual([]);
    expect(revenueByRegion([
      { id: "e", status: "paid", region: "south", lines: [] },
    ])).toEqual([
      { region: "south", totalCents: 0 },
    ]);
  });

  it("hòa doanh thu thì sắp theo mã vùng tăng dần", () => {
    const tied: Order[] = [
      {
        id: "b",
        region: "south",
        status: "paid",
        lines: [{ unitPriceCents: 1_000, quantity: 1 }],
      },
      {
        id: "a",
        region: "north",
        status: "paid",
        lines: [{ unitPriceCents: 500, quantity: 2 }],
      },
    ];
    expect(revenueByRegion(tied)).toEqual([
      { region: "north", totalCents: 1_000 },
      { region: "south", totalCents: 1_000 },
    ]);
  });

  it("không thay đổi danh sách đầu vào", () => {
    const snapshot = JSON.stringify(orders);
    revenueByRegion(orders);
    expect(JSON.stringify(orders)).toBe(snapshot);
  });
});
~~~

Những test này bao gồm **lọc, cộng dồn, thứ tự, empty và không mutate input**. Chúng không chứng minh mọi giá trị tiền tệ đều được tính đúng. Trong hệ thống thật, cần test boundary validation, số lớn, policy theo thời gian và sự khác biệt giữa `paid`, `refunded`, hoàn tiền từng phần hoặc trạng thái bị điều chỉnh.

### 5.2. So sánh triển khai cũ và mới trên cùng dữ liệu

Khi cả hai implementation có cùng hợp đồng, có thể dùng **differential test**:

~~~ts
import { expect, it } from "vitest";
import { revenueByRegionBefore } from "./revenue-before";
import { revenueByRegion } from "./revenue";
import { type Order } from "./revenue-types";

it("giữ kết quả giống triển khai cũ trên các ca đã biết", () => {
  const scenarios: readonly (readonly Order[])[] = [
    [],
    [
      {
        id: "paid-north",
        region: "north",
        status: "paid",
        lines: [{ unitPriceCents: 1_000, quantity: 2 }],
      },
    ],
    [
      { id: "skip", region: "south", status: "pending", lines: [] },
      { id: "empty", region: "central", status: "paid", lines: [] },
    ],
  ];

  for (const scenario of scenarios) {
    expect(revenueByRegion(scenario))
      .toEqual(revenueByRegionBefore(scenario));
  }
});
~~~

Đây là cách bổ sung bằng chứng **bảo toàn hành vi hiện tại**. Nếu triển khai cũ có bug và triển khai mới sao chép bug đó, test so sánh vẫn xanh. Vì thế phải luôn có **test kỳ vọng từ chính sách độc lập** như mục 5.1, không chỉ so sánh hai chương trình.

### 5.3. Bảo toàn "quan sát được" không chỉ là cùng mảng đầu ra

Với vòng lặp có side effect, cần kiểm tra:

- Có gọi hàm ghi log/audit/database **cùng số lần** không?
- Có giữ **thứ tự** thực hiện không?
- Nếu callback ném exception ở phần tử thứ ba, các phần tử sau có còn được xử lý không?
- Có dừng sớm như trước không?
- Có thay đổi trực tiếp object mà caller đang giữ không?
- Có bắt đầu tác vụ async đồng thời thay vì tuần tự không?

Nếu đổi những điều này, refactoring đã vượt ra ngoài "chỉ làm rõ vòng lặp"; cần xác nhận hợp đồng hoặc tách thành thay đổi chức năng riêng.

## 6. Phân biệt `filter`, `find`, `some` và `every`

Các phép này có tên tương tự nhưng **semantics dừng và kết quả khác nhau**.

### 6.1. Cần một phần tử đầu tiên: `find`, không phải `filter()[0]`

~~~ts
type User = Readonly<{
  id: string;
  active: boolean;
}>;

function firstActive(users: readonly User[]): User | undefined {
  return users.find((user) => user.active);
}
~~~

`find` biểu diễn rõ: **chọn phần tử đầu tiên thỏa điều kiện** và dừng ngay khi tìm thấy. Ngược lại, `users.filter((u) => u.active)[0]` thường duyệt hết để tạo một mảng dù chỉ cần một phần tử.

Thứ tự có ý nghĩa: nếu hai user cùng active, `find` trả người xuất hiện trước trong danh sách đầu vào. Nếu cần người có độ ưu tiên cao nhất, `find` trên một danh sách chưa được sắp xếp **không tự đáp ứng** hợp đồng đó.

### 6.2. Cần biết có ít nhất một: `some`

~~~ts
function hasAnyOverdue(invoices: readonly {
  dueAtMillis: number;
  paid: boolean;
}[], nowMillis: number): boolean {
  return invoices.some(
    (invoice) => !invoice.paid &&
      invoice.dueAtMillis < nowMillis
  );
}
~~~

`some` trả `true` khi gặp phần tử thỏa và có thể dừng sớm. Không cần dựng danh sách `filter(...)` rồi kiểm tra `length > 0` nếu chỉ muốn boolean.

### 6.3. Cần tất cả hợp lệ: `every`

~~~ts
function allPositiveQuantities(
  lines: readonly { quantity: number }[]
): boolean {
  return lines.every(
    (line) =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
  );
}
~~~

**Chú ý với mảng rỗng:**

- `[].some(predicate)` trả `false`.
- `[].every(predicate)` trả `true` (*vacuous truth*).

Nếu nghiệp vụ quy định "đơn hàng phải có ít nhất một dòng **và** mọi số lượng đều dương", chỉ `every` là **chưa đủ**:

~~~ts
function hasValidNonEmptyLines(
  lines: readonly { quantity: number }[]
): boolean {
  return lines.length > 0 &&
    lines.every(
      (line) =>
        Number.isSafeInteger(line.quantity) &&
        line.quantity > 0
    );
}
~~~

Việc chuyển `for` sang `every` mà quên điều kiện "không rỗng" có thể đổi hành vi nghiêm trọng.

## 7. `map` và `flatMap`: làm rõ đầu ra của một phần tử

`map` phù hợp khi **mỗi phần tử đầu vào tạo đúng một phần tử đầu ra**. `flatMap` phù hợp khi một phần tử có thể tạo ra **0, 1 hoặc nhiều phần tử** và kết quả được nối thành một mảng một chiều.

### 7.1. Biến đổi từng dòng thành DTO

~~~ts
type SaleLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type DisplayLine = Readonly<{
  label: string;
  amountCents: number;
}>;

function toDisplayLines(
  lines: readonly SaleLine[]
): DisplayLine[] {
  return lines.map((line) => ({
    label: line.sku,
    amountCents: line.unitPriceCents * line.quantity,
  }));
}
~~~

Phép biến đổi có một nhiệm vụ rõ: dòng dữ liệu → dòng để hiển thị. Nếu cần lọc những dòng bị hủy trước, có thể dùng `filter(...).map(...)` và đặt tên predicate.

### 7.2. Một đơn có nhiều dòng: `flatMap`

~~~ts
type OrderWithLines = Readonly<{
  id: string;
  lines: readonly SaleLine[];
}>;

function saleLineReferences(
  orders: readonly OrderWithLines[]
): Array<{ orderId: string; sku: string }> {
  return orders.flatMap((order) =>
    order.lines.map((line) => ({
      orderId: order.id,
      sku: line.sku,
    }))
  );
}
~~~

`flatMap` giúp nói rõ: mỗi đơn mở rộng thành **danh sách tham chiếu dòng hàng**. Nó không có nghĩa bộ xử lý sẽ tự động kiểm tra tồn kho, đồng bộ giá hoặc tránh trùng SKU; các quy tắc ấy phải được xác định riêng.

### 7.3. Cảnh báo: `map` không phải công cụ cho mọi side effect

Nếu dùng `map` để mutate object đầu vào:

~~~ts
// Anti-pattern nếu caller mong input được giữ nguyên.
const changed = lines.map((line) => {
  line.quantity += 1;
  return line;
});
~~~

`changed` là **mảng mới** nhưng các object `line` vẫn là **đối tượng cũ đã bị thay đổi**. Dùng `map` không tự bảo đảm bất biến. Nếu hợp đồng cần đầu ra mới và giữ input, tạo object mới:

~~~ts
const updated = lines.map((line) => ({
  ...line,
  quantity: line.quantity + 1,
}));
~~~

Với object lồng sâu, `{ ...line }` vẫn chỉ là sao chép nông. Việc có cần bản sao sâu hay value object bất biến phụ thuộc cấu trúc và quyền sở hữu dữ liệu thực tế.

## 8. Khi nào nên dùng `reduce`, khi nào không?

`reduce` rất hữu ích khi nó biểu diễn rõ một phép gộp có **accumulator đơn giản**, ví dụ tổng số lượng:

~~~ts
function totalQuantity(
  lines: readonly { quantity: number }[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  );
}
~~~

Biểu thức này tự nói "cộng tất cả `quantity`". Giá trị khởi tạo `0` cũng xác định cách xử lý mảng rỗng.

### 8.1. `reduce` có accumulator nhiều trạng thái có thể kém rõ

~~~ts
// Anti-pattern nếu việc đổi state cần nhiều suy luận:
const result = records.reduce((acc, record) => {
  if (record.active) {
    acc.count++;
    acc.sum += record.amountCents;
    if (record.amountCents > acc.max) {
      acc.max = record.amountCents;
    }
    acc.lastId = record.id;
  }
  return acc;
}, {
  count: 0,
  sum: 0,
  max: 0,
  lastId: "",
});
~~~

Nếu có tên nghiệp vụ rõ và dữ liệu nhỏ, đoạn trên vẫn có thể dùng được. Nhưng accumulator có nhiều trường phụ thuộc nhau; người đọc phải hiểu tất cả cùng lúc. Có thể rõ hơn khi:

- Tách **lọc** `records.filter(isActive)` và tính những đại lượng cần thiết;
- Dùng một vòng `for...of` có mục đích rõ để giữ nhiều accumulator cục bộ;
- Trích hàm `summarizeActiveRecords` và viết test cho các biên;
- Nếu luồng đang ôm nhiều trách nhiệm, chia thành các bước có tên thay vì tạo một reducer khổng lồ.

**Mutation cục bộ trong `reduce` không tự động sai**, nhưng cú pháp `reduce` không làm nó dễ đọc hơn. Chọn theo độ rõ của mục đích và bất biến.

### 8.2. Không phải mọi grouping đều cần `reduce`

Gom doanh thu theo vùng có thể được viết bằng reducer:

~~~ts
const byRegion = paidAmounts.reduce(
  (map, { region, amountCents }) => {
    map.set(
      region,
      (map.get(region) ?? 0) + amountCents
    );
    return map;
  },
  new Map<Region, number>()
);
~~~

Nhưng đây vẫn là **mutation của Map** với một câu `return map` bổ sung. Nếu một vòng `for...of` chỉ ba dòng diễn đạt rõ hơn, không có lý do bắt buộc thay nó. `Map` có thể mang nhiều giá trị hơn việc dùng object động: key và kiểu của chúng rõ, thao tác nhóm trực tiếp.

Nếu dùng `reduce` để tạo object mới ở **mỗi lần lặp** bằng spread:

~~~ts
// Có thể tốn nhiều sao chép khi nhiều phần tử/nhóm.
const grouped = paidAmounts.reduce(
  (acc, item) => ({
    ...acc,
    [item.region]: (acc[item.region] ?? 0) + item.amountCents,
  }),
  {} as Record<string, number>
);
~~~

phần object cũ có thể bị sao chép lặp lại. Với số nhóm rất nhỏ, chi phí có thể không đáng kể, nhưng không nên mặc định cách này nhanh hoặc dễ hiểu hơn `Map` được xây cục bộ. Hãy đo khi đường chạy có ràng buộc hiệu năng.

## 9. Thứ tự biến đổi là một phần của hành vi

Một chuỗi có tên đẹp vẫn có thể **đổi semantics** nếu hoán đổi các bước không tương đương.

### 9.1. `filter().map()` không luôn tương đương `map().filter()`

~~~ts
type RawLine = Readonly<{
  active: boolean;
  priceText: string;
}>;

function parseActivePrices(lines: readonly RawLine[]): number[] {
  return lines
    .filter((line) => line.active)
    .map((line) => {
      const price = Number(line.priceText);
      if (!Number.isFinite(price)) {
        throw new Error("Invalid price");
      }
      return price;
    });
}
~~~

Giả sử một dòng **không active** chứa `priceText = "invalid"`. Phiên bản trên **lọc trước**, nên không gọi parser cho dòng đó. Nếu đổi thành `map(parse).filter(...)`, parser có thể ném lỗi cho một dòng vốn phải bỏ qua. Muốn thay thứ tự, phải chứng minh việc đánh giá và lỗi của các callback không thay đổi điều hợp đồng yêu cầu.

**Cũng cần kiểm tra chính sách nghiệp vụ:** liệu dòng bị loại có được phép chứa dữ liệu không hợp lệ hay dữ liệu đầu vào phải validate đầy đủ trước khi lọc? Đó là quyết định về boundary validation, không nên được suy ra từ tối ưu pipeline.

### 9.2. Dừng sớm không tương đương duyệt hết

~~~ts
function firstFailure(
  checks: readonly (() => boolean)[]
): number | undefined {
  for (let i = 0; i < checks.length; i++) {
    if (!checks[i]()) return i;
  }
  return undefined;
}
~~~

Vòng này dừng ngay ở kiểm tra thất bại đầu tiên. Thay bằng `checks.map(check => check())` rồi tìm phần tử `false` sẽ chạy **tất cả** callback, có thể gây thêm I/O, lỗi hoặc tác dụng phụ. Nếu chỉ cần chỉ số đầu tiên, có thể dùng `findIndex` trên mảng với predicate:

~~~ts
function firstFailureIndex(
  checks: readonly (() => boolean)[]
): number | undefined {
  const index = checks.findIndex((check) => !check());
  return index < 0 ? undefined : index;
}
~~~

Hai cách cùng dừng sớm khi phát hiện lỗi, trong phạm vi mảng callback thông thường. Nên viết test về **số lần gọi** nếu đó là phần hợp đồng.

### 9.3. `sort` sửa mảng, `reverse` cũng sửa mảng

~~~ts
const original = [3, 1, 2];
const sorted = original.sort((a, b) => a - b);

// original hiện là [1, 2, 3], vì sort sửa tại chỗ.
~~~

Nếu hàm có hợp đồng không mutate input, hãy tạo mảng riêng:

~~~ts
function sortedNumbers(values: readonly number[]): number[] {
  return [...values].sort((a, b) => a - b);
}
~~~

Một số runtime hỗ trợ `toSorted`, trả mảng mới mà không sửa nguồn. Cần kiểm tra môi trường mục tiêu trước khi dùng API hiện đại này. Trong mọi trường hợp, **quy tắc so sánh, tính ổn định của thứ tự khi bằng nhau và tie-break** phải được xác định theo hợp đồng; tránh dựa vào những kết quả thứ tự không được quy định rõ.

### 9.4. Mảng thưa (*sparse arrays*) có semantics riêng

Trong JavaScript, một mảng có **lỗ trống** không giống một mảng chứa `undefined` ở tất cả vị trí. `map`, `filter`, `reduce`, `forEach` thường không gọi callback đối với lỗ trống; `find`/một số API tìm kiếm có semantics truy cập khác. Vòng `for...of` có thể duyệt các vị trí trống dưới dạng `undefined`.

Trong dữ liệu nghiệp vụ đã validate từ JSON, thường nên chuẩn hóa thành **mảng đặc** (không có lỗ trống) hoặc xác định rõ cách xử lý `undefined`. Nếu code hiện xử lý sparse array một cách có chủ đích, cần thêm test cụ thể trước khi đổi kiểu vòng lặp.

## 10. Async: `forEach(async ...)` không phải cách chờ tuần tự

Một lỗi phổ biến khi "làm mới" vòng lặp là thay `for...of` có `await` bằng `forEach(async (...) => ...) ` rồi nghĩ rằng cả nhóm đã được chờ hoàn tất.

### 10.1. Anti-pattern: `forEach` không chờ Promise của callback

~~~ts
async function notifyAllWrong(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  users.forEach(async (user) => {
    await send(user);
  });
  // Hàm có thể hoàn tất khi các lệnh send còn đang chạy.
}
~~~

`forEach` không thu nhận và `await` các Promise mà callback trả về. Ngoại lệ/rejection có thể không được lan truyền theo cách caller mong đợi; thứ tự hoàn tất cũng không được bảo đảm.

### 10.2. Cần tuần tự và dừng khi lỗi: `for...of`

~~~ts
type User = Readonly<{ id: string }>;

async function notifySequentially(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  for (const user of users) {
    await send(user);
  }
}
~~~

Hàm này chờ xong từng lượt trước khi sang lượt tiếp theo. Nếu `send` reject, hàm dừng và reject; các phần tử sau **không được gửi**. Đó có thể là điều cần thiết với workflow có thứ tự hoặc phụ thuộc kết quả của bước trước.

### 10.3. Các tác vụ độc lập có thể chạy đồng thời: `Promise.all`

~~~ts
async function notifyConcurrently(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  await Promise.all(
    users.map((user) => send(user))
  );
}
~~~

`Promise.all` khởi chạy các tác vụ từ những Promise được tạo trong `map`, rồi chờ cả nhóm thành công hoặc reject khi một Promise bị reject. **Nó không tự hủy những tác vụ khác khi một tác vụ lỗi.** Với nhiều nghìn request, không nên mặc định chạy đồng thời không giới hạn; cần chiến lược concurrency limit, backpressure, rate limit và retry thích hợp.

**Chọn dựa trên hợp đồng:**

| Yêu cầu | Cách thường phù hợp |
| --- | --- |
| Bước sau phụ thuộc bước trước | `for...of` với `await` |
| Cần dừng ngay khi lỗi và không bắt đầu tác vụ sau | `for...of` với `await` |
| Các tác vụ độc lập, số lượng nhỏ, được phép song song | `Promise.all(items.map(...))` |
| Tải lớn, giới hạn tốc độ/kết nối | Bộ điều phối có **concurrency limit** |
| Muốn thu tất cả thành công và thất bại | Xem xét `Promise.allSettled` cùng chính sách tổng hợp lỗi |

Không đổi mô hình tuần tự sang đồng thời dưới danh nghĩa "refactor vòng lặp". Việc đó có thể thay đổi **thứ tự side effect, hiệu năng, lỗi, retry và tính nhất quán**.

## 11. Hiệu năng và bộ nhớ: pipeline không phải miễn phí

Trong JavaScript, các phép `filter`, `map` trên mảng thường tạo **mảng kết quả trung gian**. Một chuỗi:

~~~ts
const summary = orders
  .filter(isPaid)
  .map(toAmount)
  .filter(isPositive)
  .map(toDisplayRow);
~~~

có thể tạo nhiều mảng và duyệt qua các phần tử nhiều lần. Với một tập dữ liệu vài chục hoặc vài trăm phần tử, chi phí này thường có thể chấp nhận được nếu code dễ hiểu hơn. Với luồng xử lý hàng triệu bản ghi, cấp phát và GC có thể trở thành chi phí đáng kể.

### 11.1. So sánh theo cấu trúc thuật toán

| Phương án | Thời gian kỳ vọng trong ví dụ báo cáo | Bộ nhớ bổ sung | Điểm mạnh |
| --- | --- | --- | --- |
| Một vòng `for...of` xử lý đơn và Map | Tuyến tính theo tổng số đơn + dòng, cộng chi phí sort nhóm | Chủ yếu Map và kết quả | Ít mảng trung gian, dễ kiểm soát trạng thái |
| `filter → map → for...of Map` | Vẫn tuyến tính theo số đơn + dòng, cộng sort nhóm | Thêm mảng paid và paidAmounts | Rõ bước nghiệp vụ, đơn giản để test từng bước |
| Dùng `reduce` vào Map | Tuyến tính với điều kiện Map lookup thông thường | Map và kết quả | Có thể ngắn, nhưng accumulator phức tạp dễ khó đọc |
| Nối mảng mới bằng spread ở mỗi lượt | Có thể tạo chi phí lặp lại cao khi tăng kích thước | Nhiều mảng tạm | Có ích ở cấu trúc nhỏ, nhưng cần cân nhắc hot path |
| Lọc + tìm tuyến tính lặp nhiều lần | Có thể lên gần bậc hai nếu mỗi phần tử quét cả tập | Tùy cách cài | Dễ viết nhưng khó mở rộng |

Với dữ liệu lớn, một `Map` hoặc chỉ mục có thể tránh tìm kiếm lặp lại:

~~~ts
// Kém phù hợp khi nhiều lookup: mỗi lần tìm tuyến tính.
function findPrice(
  sku: string,
  prices: readonly { sku: string; cents: number }[]
): number | undefined {
  return prices.find((item) => item.sku === sku)?.cents;
}

// Khi có nhiều lookup trên cùng một tập, có thể lập chỉ mục.
const priceIndex = new Map(
  prices.map((item) => [item.sku, item.cents] as const)
);
const foundPrice = priceIndex.get("sku-1");
~~~

Đoạn `prices` ở ví dụ thứ hai giả định đã có sẵn trong scope. Chọn Map phải xét **ngữ nghĩa khi SKU trùng**: `new Map` giữ giá trị của lần xuất hiện sau cùng, trong khi `find` trả lần xuất hiện đầu tiên. Nếu có duplicate key, chuyển từ `find` sang Map **không bảo toàn hành vi** trừ khi đã xác nhận cách xử lý trùng.

### 11.2. Đừng đánh đổi độ rõ vì một giả định về tốc độ

Đánh giá theo dữ liệu đại diện:

- Số phần tử, độ lớn mỗi object và số nhóm có thể xuất hiện;
- Thời gian CPU, số cấp phát, bộ nhớ đỉnh và GC;
- Thời gian thực hiện toàn tác vụ, kể cả I/O nếu có;
- Mức ổn định khi tải cao, không chỉ một benchmark vi mô;
- Độ phức tạp thay đổi và số lỗi thực tế từ phương án mới.

Nếu phiên bản `for...of` rõ ràng hơn và nhanh hơn với tải thật, **giữ `for...of` là quyết định đúng**. Nếu pipeline làm rõ ý định mà không vi phạm ràng buộc hiệu năng, pipeline có thể đáng giá. Không có quy tắc hiệu năng chung "functional luôn chậm" hay "functional luôn nhanh".

## 12. Hướng dẫn chọn refactoring cho vòng lặp

~~~mermaid
flowchart TD
    A["Gặp vòng lặp khó hiểu"] --> B["Đặt tên hành vi, input, output, side effect"]
    B --> C{"Mục tiêu là biến đổi dữ liệu thuần?"}
    C -- "Không" --> D["Xem for...of, workflow, state machine hoặc helper có tên"]
    C -- "Có" --> E{"Có cần dừng sớm?"}
    E -- "Có" --> F["find / some / every / findIndex hoặc break rõ nghĩa"]
    E -- "Không" --> G{"Có các giai đoạn lọc/biến đổi riêng?"}
    G -- "Có" --> H["filter / map / flatMap, đặt tên bước"]
    G -- "Không" --> I["reduce đơn giản hoặc vòng lặp có mục đích"]
    H --> J["Cân nhắc grouping, sort và dữ liệu trung gian"]
    I --> J
    D --> K["Kiểm tra order, errors, side effect và async"]
    F --> K
    J --> K
    K --> L["Viết test trước/sau và đo nếu hot path"]
    L --> M{"Rõ hơn và giữ hợp đồng?"}
    M -- "Có" --> N["Chấp nhận refactoring"]
    M -- "Không" --> O["Điều chỉnh hoặc giữ vòng lặp gốc"]
~~~

### Bước 1 — Gọi tên kết quả mong muốn

Thay vì "muốn dùng `reduce`", hãy nói: **"tính tổng tiền các đơn paid theo vùng, rồi sắp xếp giảm dần"**. Tên use case tạo tiêu chí chọn phép xử lý.

### Bước 2 — Ghi nhận hành vi hiện tại

Liệt kê ca rỗng, ngưỡng, phần tử trùng, dữ liệu không hợp lệ, thứ tự, exception và tác dụng phụ. Nếu vòng lặp hiện tại có lỗi, ghi riêng để phân biệt **bug fix** với **refactoring giữ hành vi**.

### Bước 3 — Chọn ranh giới mỗi phép biến đổi

Một pipeline thường dễ đọc khi mỗi bước có một vai trò rõ như `filterPaidOrders`, `toRevenueAmount`, `groupByRegion`, `sortRevenueRows`. Nhưng **không bắt buộc tạo function cho mọi lambda một dòng**; tên chỉ có ích khi nó biểu đạt khái niệm miền hoặc phần logic đủ phức tạp.

### Bước 4 — Kiểm tra cách xử lý trạng thái

Có thay đổi input hay object của caller không? Có tạo bản sao phòng vệ khi cần không? Có mở đường mutation tới cache/module global không? Một vòng lặp dùng biến tích lũy cục bộ thường an toàn; một chain dùng callback mutate object chia sẻ vẫn có thể là Mutable Data hoặc Global Data smell.

### Bước 5 — Xác nhận thứ tự và async

Đối chiếu việc dừng sớm, thứ tự đánh giá predicate, thứ tự kết quả, vị trí làm tròn, việc `sort` sửa mảng và mô hình `await`. Đây thường là nơi refactoring tưởng như "đổi cú pháp" làm thay đổi hành vi.

### Bước 6 — Đánh giá bằng test và chi phí bảo trì

Chạy characterization tests, business tests và integration tests khi có I/O. Nếu có yêu cầu hiệu năng, benchmark trên tải đại diện. Hỏi một reviewer: **nhìn các bước mới có nhanh chóng trả lời được "đơn nào được tính" và "tiền được gộp như thế nào" không?**

## 13. Những ngộ nhận cần tránh

**"Có `for` tức là code smell."** Sai. Một vòng `for...of` ngắn, có ý định rõ và mutation cục bộ là lựa chọn tốt trong nhiều thuật toán.

**"Chuyển sang `reduce` là functional nên chắc chắn dễ đọc hơn."** Không. Reducer có nhiều trường, `if` lồng và mutate accumulator có thể khó theo dõi hơn vòng lặp.

**"`map` luôn không mutate."** Không. `map` tạo mảng kết quả, nhưng callback có thể thay đổi phần tử nguồn hoặc trạng thái toàn cục.

**"`filter` rồi lấy phần tử đầu tiên giống `find` trong mọi trường hợp."** Không. `find` dừng sớm; `filter` tạo cả mảng và có thể gọi predicate nhiều lần hơn.

**"`every` dùng được để kiểm tra danh sách có ít nhất một phần tử hợp lệ."** Không. Với mảng rỗng, `every` trả `true`; cần thêm điều kiện không rỗng nếu nghiệp vụ yêu cầu.

**"Đổi thứ tự `filter` và `map` không ảnh hưởng kết quả."** Không luôn đúng: exception, side effect, lỗi dữ liệu và thứ tự đánh giá có thể thay đổi.

**"`forEach(async)` chờ xong tất cả."** Không. `forEach` không chờ Promise callback; cần `for...of await` hoặc mô hình Promise phù hợp.

**"Một pipeline có nhiều bước luôn nhanh hơn."** Không. Các mảng trung gian và cấp phát có chi phí, đặc biệt ở hot path.

**"Đổi từ `find` sang Map lookup luôn tương đương."** Không nếu có khóa trùng hoặc logic lựa chọn phần tử đầu tiên/cuối cùng khác nhau.

**"Refactoring chỉ cần số tiền bằng nhau."** Chưa đủ nếu thứ tự, số lần gọi, lỗi hoặc trạng thái bị mutate là phần hợp đồng.

## 14. Bài tập chẩn đoán và lựa chọn kỹ thuật

### Tình huống A — Tìm đơn đầu tiên bị quá hạn

Code dùng `orders.filter(isOverdue)[0]`. Dữ liệu có thể rất lớn; chỉ cần đơn đầu tiên theo thứ tự ưu tiên đã xác định sẵn.

**Câu hỏi:** nên đổi sang phép nào?

**Gợi ý:** `find(isOverdue)` diễn đạt đúng ý định và dừng sớm. Kiểm tra `isOverdue` không có side effect phải chạy trên mọi phần tử, và danh sách đã có thứ tự ưu tiên đúng.

### Tình huống B — Chỉ muốn biết có lỗi

Một hàm tạo mảng `invalid = lines.filter(notValid)` rồi trả `invalid.length > 0`. Không có nhu cầu liệt kê lỗi.

**Gợi ý:** cân nhắc `lines.some(notValid)`. Nếu hệ thống bắt buộc thu thập **tất cả** thông báo lỗi hoặc thực hiện audit cho mọi dòng, đổi sang `some` sẽ bỏ qua các dòng sau khi gặp lỗi đầu tiên; không được refactor máy móc.

### Tình huống C — Báo cáo vừa lọc, tính tiền và gom nhóm

Một vòng 80 dòng vừa bỏ đơn chưa thanh toán, vừa tính các dòng và cộng theo vùng, cuối cùng sắp xếp. Hàm không có I/O.

**Gợi ý:** tách ý định `filter(isPaid)` → `map(toAmount)` → gom theo `Map` → sắp xếp. Giữ `for...of` ở đoạn group nếu rõ hơn một reducer phức tạp. Test nhóm rỗng, vùng không có đơn paid, tie-break và không mutate input.

### Tình huống D — `reduce` 12 trường trạng thái

Một reviewer yêu cầu chuyển vòng `for...of` đang dễ đọc thành `reduce` với accumulator chứa 12 trường, mỗi nhánh cập nhật nhiều trường.

**Gợi ý:** hỏi lợi ích thực. Có thể giữ vòng lặp với helper có tên và các bất biến rõ, hoặc tách trách nhiệm trước. **Ngắn về dòng không đồng nghĩa ngắn về nhận thức**.

### Tình huống E — Gửi email theo thứ tự

Một workflow yêu cầu gửi thông báo 1 xong mới được gửi thông báo 2. Developer chuyển `for...of await` thành `Promise.all(items.map(send))`.

**Gợi ý:** đó là thay đổi hành vi: các tác vụ có thể chạy đồng thời, thứ tự tác dụng phụ không được bảo đảm; lỗi của một tác vụ không tự hủy các tác vụ khác. Giữ xử lý tuần tự nếu hợp đồng yêu cầu.

### Tình huống F — Sắp xếp trên mảng cache

Một function nhận danh sách `products` từ cache rồi gọi `products.sort(comparePrice)` để hiển thị. Request khác thấy thứ tự cache bị đổi.

**Gợi ý:** nếu cần giữ thứ tự mảng nguồn, dùng `[...products].sort(comparePrice)` hoặc `toSorted` trên runtime hỗ trợ. Với object phần tử mutable, bản sao mảng chưa cô lập được mutation từng product.

### Tình huống G — Lập chỉ mục giá theo SKU

Đoạn cũ dùng `prices.find((p) => p.sku === sku)` để lấy giá đầu tiên. Phương án mới tạo `new Map(prices.map(...))`. Trong dữ liệu lịch sử đôi khi có hai bản ghi cùng SKU.

**Gợi ý:** Map mặc định giữ giá trị **bản ghi cuối cùng** của một khóa, khác với `find` chọn bản ghi đầu tiên. Phải xác định quy tắc xử lý duplicate hoặc chuẩn hóa dữ liệu trước khi chuyển, không chỉ so độ phức tạp thời gian.

### Tình huống H — Dòng hàng chưa active có giá lỗi

Pipeline cũ `filter(isActive).map(parsePrice)`. Developer đổi `map(parsePrice).filter(isActive)` để "đỡ duyệt nhiều lần".

**Gợi ý:** parse giá của dòng chưa active có thể ném lỗi, nghĩa là phép đổi thứ tự không tương đương. Cần xem boundary có buộc validate mọi dòng hay không và kiểm thử trường hợp không active với giá lỗi.

### Tình huống I — Vòng lặp có `break` khi đủ hạn mức

Thuật toán lấy các công việc theo thứ tự cho đến khi đạt hạn mức CPU; mỗi lần xử lý thay đổi hạn mức còn lại. Developer đề nghị `jobs.map(processJob)` cho gọn.

**Gợi ý:** `map` xử lý tất cả phần tử và không cung cấp dừng sớm theo cùng semantics. Vòng lặp tường minh có biến hạn mức rõ, guard và `break` có thể là mô hình dễ đọc và đúng hơn. Nếu muốn tách, đặt tên helper cho quyết định "còn đủ ngân sách" và test thứ tự/dừng.

## 15. Checklist khi review vòng lặp và pipeline

- [ ] Đã viết được **một câu diễn đạt mục tiêu nghiệp vụ** của vòng lặp.
- [ ] Đã phân biệt lọc, biến đổi, gộp, tìm kiếm, kiểm tra điều kiện, nhóm và tác dụng phụ.
- [ ] Đã chọn `filter`, `map`, `reduce`, `find`, `some`, `every`, `flatMap` theo đúng ý nghĩa, không theo phong cách.
- [ ] Đã cân nhắc giữ `for...of` khi dừng sớm, async tuần tự hoặc mutation cục bộ rõ hơn.
- [ ] Đã xác nhận **thứ tự xử lý**, **short-circuit**, ngoại lệ và số lần gọi callback được giữ.
- [ ] Đã kiểm tra **danh sách rỗng, khóa trùng, ngưỡng số và tie-break**.
- [ ] Đã xem `sort`/`reverse` có sửa mảng của caller hoặc cache không.
- [ ] Đã tránh `map` chỉ để side effect và `forEach(async)` khi cần chờ tác vụ.
- [ ] Đã kiểm tra aliasing và mutation của **phần tử object**, không chỉ mảng ngoài.
- [ ] Đã có test kỳ vọng nghiệp vụ và test so sánh trước/sau khi thích hợp.
- [ ] Đã đo CPU, bộ nhớ và cấp phát nếu hàm nằm trên hot path, không suy diễn từ độ ngắn của code.
- [ ] Đã đánh giá sau refactor: các bước có tên rõ, ít trách nhiệm trộn và dễ xác định nơi đổi quy tắc hơn chưa.

### Ghi nhớ

**Phép xử lý tập hợp và chuỗi biến đổi là công cụ diễn đạt ý định, không phải mục tiêu tự thân.** Với một vòng lặp khó hiểu, hãy xác định hành vi cần bảo toàn, chia những công đoạn thực sự độc lập thành `filter`, `map`, `reduce` hoặc helper có tên, nhưng giữ vòng lặp tường minh nơi nó diễn đạt grouping, dừng sớm, mutation cục bộ hay workflow tốt hơn. Refactoring thành công khi người đọc hiểu **dữ liệu đi qua những bước nào và vì sao**, test chứng minh không đổi hợp đồng, và chi phí hiệu năng vẫn phù hợp với bối cảnh.
