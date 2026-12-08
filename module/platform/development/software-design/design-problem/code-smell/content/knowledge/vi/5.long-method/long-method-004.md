# Phân biệt hàm dài có cấu trúc rõ với hàm ngắn nhưng khó hiểu

Một hàm 60 dòng không nhất thiết khó bảo trì hơn hàm 6 dòng. Độ dài chỉ cho biết **lượng mã cần nhìn**, còn khả năng hiểu phụ thuộc vào cách mã thể hiện ý định, tổ chức trách nhiệm, điều khiển luồng, xử lý dữ liệu và tác dụng phụ. Có những hàm dài mô tả một quy trình mạch lạc từ đầu đến cuối; cũng có những hàm ngắn giấu quá nhiều quyết định trong một biểu thức, khiến người đọc phải giải mã từng ký hiệu mới biết chương trình làm gì.

Bài học nằm trong chương **Hàm quá dài** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách phát hiện các code smell như **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring thích hợp. Ở bài này, ta tập trung vào kỹ năng chẩn đoán: **không kết luận chỉ từ số dòng; hãy đánh giá mức dễ hiểu và chi phí thay đổi thực tế**.

## 1. Hai câu hỏi khác nhau: "dài bao nhiêu?" và "khó hiểu vì sao?"

**Long Method** là một code smell thường dùng để chỉ phương thức/hàm chứa quá nhiều công việc hoặc chi tiết khiến việc hiểu, kiểm thử và sửa đổi trở nên khó khăn. "Dài" là dấu hiệu dễ quan sát, nhưng chưa phải chẩn đoán về nguyên nhân.

Khi đọc hàm, nên tách bạch:

- **Độ dài vật lý:** số dòng hoặc số câu lệnh. Đây là chỉ số mô tả kích thước, bị ảnh hưởng bởi cách định dạng và ngôn ngữ.
- **Độ phức tạp điều khiển:** số nhánh, vòng lặp, điều kiện lồng nhau và số đường đi cần xem xét.
- **Độ phức tạp nhận thức:** mức người đọc phải ghi nhớ ngữ cảnh, điều kiện trước đó, trạng thái ẩn, tác dụng phụ và quan hệ giữa các bước.
- **Độ gắn kết trách nhiệm:** các bước phục vụ cùng một mục tiêu hay nhiều lý do thay đổi không liên quan?
- **Độ dễ thay đổi:** với một yêu cầu cụ thể, người sửa phải hiểu và chạm vào bao nhiêu nơi, có dễ làm hỏng hành vi khác không?

| Khía cạnh | Hàm dài có cấu trúc rõ | Hàm ngắn nhưng khó hiểu |
| --- | --- | --- |
| **Mục đích** | Tên và các bước cùng phục vụ một kết quả | Tên mơ hồ, nhiều mục đích bị nén chung |
| **Luồng điều khiển** | Các pha tuần tự, điều kiện rõ, ít nhảy qua lại | Nhiều toán tử lồng nhau, short-circuit, nhánh ẩn |
| **Dữ liệu** | Tên biến thể hiện ý nghĩa, trạng thái chuyển đổi dễ lần theo | Ký hiệu một chữ, magic number, ép kiểu, trạng thái ẩn |
| **Tác dụng phụ** | Được đặt ở ranh giới dễ nhận diện | Gọi I/O hoặc sửa trạng thái trong biểu thức tưởng như chỉ tính toán |
| **Phạm vi thay đổi** | Một lý do thay đổi tương đối thống nhất | Một dòng ngắn có thể trộn quy tắc giá, phân quyền và lưu dữ liệu |
| **Kiểm thử** | Các nhánh và đầu ra có thể xác định thành ca test | Khó liệt kê tổ hợp điều kiện, lỗi có thể ẩn trong toán tử |

Không nên suy ra rằng **hàm ngắn mặc định là tốt**, hay **hàm dài mặc định cần tách**. Cần xem xét cả nội dung bên trong lẫn cách hàm được sử dụng bởi các thành phần khác.

## 2. Ví dụ A: hàm tương đối dài nhưng dễ theo dõi

Giả sử hệ thống cần tạo báo cáo các đơn đã thanh toán của một ngày: lọc đơn theo ngày và trạng thái, cộng số lượng/money theo từng đơn, sắp xếp mã đơn rồi tính tổng. Dữ liệu đầu vào đã được kiểm tra ở biên hệ thống; số tiền dùng đơn vị nhỏ nhất của tiền tệ, nằm trong miền số an toàn của JavaScript.

~~~ts
type Sale = {
  id: string;
  day: string;
  status: "pending" | "paid" | "refunded";
  lines: readonly {
    unitPriceCents: number;
    quantity: number;
  }[];
};

type ReportRow = {
  saleId: string;
  itemCount: number;
  grossCents: number;
};

type DailySalesReport = {
  day: string;
  rows: ReportRow[];
  saleCount: number;
  grossCents: number;
};

export function summarizePaidSalesForDay(
  sales: readonly Sale[],
  requestedDay: string
): DailySalesReport {
  const rows: ReportRow[] = [];

  // Pha 1: Chọn các giao dịch thuộc báo cáo.
  for (const sale of sales) {
    if (sale.day !== requestedDay) continue;
    if (sale.status !== "paid") continue;

    // Pha 2: Tổng hợp các dòng của từng giao dịch.
    let itemCount = 0;
    let grossCents = 0;
    for (const line of sale.lines) {
      itemCount += line.quantity;
      grossCents += line.unitPriceCents * line.quantity;
    }

    rows.push({
      saleId: sale.id,
      itemCount,
      grossCents,
    });
  }

  // Pha 3: Sắp xếp kết quả để báo cáo ổn định.
  rows.sort((left, right) =>
    left.saleId.localeCompare(right.saleId)
  );

  // Pha 4: Tính tổng từ các dòng đã chọn.
  let grossCents = 0;
  for (const row of rows) {
    grossCents += row.grossCents;
  }

  return {
    day: requestedDay,
    rows,
    saleCount: rows.length,
    grossCents,
  };
}
~~~

Hàm có khá nhiều dòng vì nó nêu rõ kiểu dữ liệu, các pha và thao tác duyệt. Điều giúp người đọc hiểu được là:

1. **Mục tiêu duy nhất:** tạo báo cáo doanh thu của các đơn đã thanh toán theo ngày. Không có thao tác gửi email hay ghi cơ sở dữ liệu bị trộn vào.
2. **Các pha có thứ tự tự nhiên:** chọn dữ liệu → tổng hợp từng đơn → sắp xếp → tính tổng → trả kết quả.
3. **Tên mang ý nghĩa miền nghiệp vụ:** \`sale\`, \`itemCount\`, \`grossCents\`, \`requestedDay\` đều giảm nhu cầu nhớ biến tạm.
4. **Điều kiện dễ nhận ra:** hai \`continue\` xác định rõ những đơn bị loại, thay vì điều kiện phủ định lồng sâu.
5. **Tác dụng phụ được giới hạn:** hàm chỉ thao tác trên \`rows\` mới tạo; không sắp xếp hay chỉnh sửa mảng \`sales\` đầu vào.
6. **Có thể đặt ca test theo từng pha:** đơn khác ngày, đơn chưa thanh toán, đơn có nhiều dòng, thứ tự và tổng tiền.

Đây **không phải khẳng định hàm đã tối ưu**. Nếu nhóm thường xuyên phải thay riêng quy tắc lọc, cách tính doanh thu và cách biểu diễn báo cáo, chúng có thể trở thành ba lý do thay đổi độc lập. Khi đó, tách những pha ấy ra thành hàm có tên rõ có thể hợp lý. Nhưng nếu toàn bộ quy trình đơn giản, ít thay đổi và dễ kiểm thử, việc tách mỗi câu lệnh ra một helper có thể làm người đọc phải nhảy qua nhiều file.

### 2.1. Kiểm tra hành vi của hàm dài

Ví dụ test Vitest (giả sử hàm được export từ \`daily-report.ts\`):

~~~ts
import { describe, expect, it } from "vitest";
import { summarizePaidSalesForDay } from "./daily-report";

describe("báo cáo bán hàng theo ngày", () => {
  it("lọc đúng, cộng số lượng và sắp xếp mã đơn", () => {
    const sales = [
      {
        id: "B",
        day: "2026-01-03",
        status: "paid",
        lines: [{ unitPriceCents: 500, quantity: 2 }],
      },
      {
        id: "C",
        day: "2026-01-03",
        status: "pending",
        lines: [{ unitPriceCents: 900, quantity: 1 }],
      },
      {
        id: "A",
        day: "2026-01-03",
        status: "paid",
        lines: [{ unitPriceCents: 200, quantity: 3 }],
      },
      {
        id: "D",
        day: "2026-01-04",
        status: "paid",
        lines: [{ unitPriceCents: 700, quantity: 1 }],
      },
    ] as const;

    expect(summarizePaidSalesForDay(sales, "2026-01-03")).toEqual({
      day: "2026-01-03",
      rows: [
        { saleId: "A", itemCount: 3, grossCents: 600 },
        { saleId: "B", itemCount: 2, grossCents: 1000 },
      ],
      saleCount: 2,
      grossCents: 1600,
    });
  });

  it("trả báo cáo rỗng khi không có đơn phù hợp", () => {
    expect(summarizePaidSalesForDay([], "2026-01-03")).toEqual({
      day: "2026-01-03",
      rows: [],
      saleCount: 0,
      grossCents: 0,
    });
  });
});
~~~

Test đang kiểm tra hợp đồng đầu ra, không kiểm tra xem hàm có bao nhiêu dòng hay dùng bao nhiêu helper. Nhờ vậy, nếu có lý do tách hàm sau này, nhóm có lưới an toàn để giữ hành vi.

## 3. Ví dụ B: hàm rất ngắn nhưng nén nhiều quyết định

Xét phép tính tiền của giỏ hàng: khách hoạt động có tổng giỏ từ 10.000 cent trở lên được giảm 15% nếu là VIP, 5% nếu là khách tiêu chuẩn; ở nhánh đủ điều kiện, đơn giao nhanh cộng thêm 1.299 cent. Hàm được viết rất ngắn:

~~~ts
type Member = { active: boolean; tier: "vip" | "standard" };
type Cart = {
  lines: readonly { unitPriceCents: number; quantity: number }[];
  expedited: boolean;
};

function due(c: Cart, m: Member): number {
  const s = c.lines.reduce(
    (v, l) => v + l.unitPriceCents * l.quantity, 0
  );
  return !m.active || s < 10000
    ? s
    : Math.round(s * (m.tier === "vip" ? 0.85 : 0.95))
      + (c.expedited ? 1299 : 0);
}
~~~

Chỉ một \`return\` đã trộn **điều kiện đủ giảm giá**, **hai mức giảm**, **làm tròn** và **phí giao nhanh**. Những điều khó đọc không nằm ở số dòng:

- Tên \`due\`, \`c\`, \`m\`, \`s\`, \`v\`, \`l\` buộc người đọc suy ra ý nghĩa từ phép tính.
- Các số \`10000\`, \`0.85\`, \`0.95\`, \`1299\` là **magic numbers** chưa được đặt tên theo quy tắc.
- Toán tử ba ngôi nằm trong toán tử ba ngôi, cộng với \`||\`, khiến người đọc phải tự dựng cây quyết định.
- **Phí giao nhanh chỉ xuất hiện ở nhánh được giảm giá.** Với khách chưa hoạt động hoặc giỏ dưới ngưỡng, hàm trả nguyên tổng tiền *dù chọn giao nhanh*. Đây có thể là lỗi nghiệp vụ, nhưng cũng có thể là hành vi cũ có chủ đích.
- Chỉ một thay đổi về điều kiện đủ giảm giá có thể vô tình ảnh hưởng tới cách tính giao nhanh.

Ta có thể đánh dấu hàm này là **khó hiểu, nhiều quyết định bị nén**, dù nó **không dài về số dòng**. Điều cần làm là khai triển ý định, kiểm tra yêu cầu và bổ sung test trước khi thay cấu trúc. Không nên tự suy ra lỗi nghiệp vụ từ trực giác rồi âm thầm sửa trong cùng đợt refactoring.

### 3.1. Refactoring giữ nguyên hành vi trước

Ví dụ sau giữ lại **đúng thứ tự tính toán và cách chia nhánh của mã cũ**, kể cả hành vi phí giao nhanh có vẻ bất thường:

~~~ts
type Member = { active: boolean; tier: "vip" | "standard" };
type Cart = {
  lines: readonly { unitPriceCents: number; quantity: number }[];
  expedited: boolean;
};

const MIN_DISCOUNT_SUBTOTAL_CENTS = 10_000;
const VIP_PAYABLE_RATE = 0.85;
const STANDARD_PAYABLE_RATE = 0.95;
const EXPEDITED_FEE_CENTS = 1_299;

function calculateSubtotalCents(cart: Cart): number {
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
}

function qualifiesForDiscount(
  member: Member,
  subtotalCents: number
): boolean {
  return member.active &&
    subtotalCents >= MIN_DISCOUNT_SUBTOTAL_CENTS;
}

function applyMemberDiscountCents(
  subtotalCents: number,
  tier: Member["tier"]
): number {
  const payableRate =
    tier === "vip" ? VIP_PAYABLE_RATE : STANDARD_PAYABLE_RATE;
  return Math.round(subtotalCents * payableRate);
}

export function totalDueCents(cart: Cart, member: Member): number {
  const subtotalCents = calculateSubtotalCents(cart);

  // Bảo toàn nhánh cũ: chưa đủ điều kiện thì trả nguyên tổng.
  if (!qualifiesForDiscount(member, subtotalCents)) {
    return subtotalCents;
  }

  const discountedCents =
    applyMemberDiscountCents(subtotalCents, member.tier);
  const expeditedFeeCents =
    cart.expedited ? EXPEDITED_FEE_CENTS : 0;

  return discountedCents + expeditedFeeCents;
}
~~~

Bản mới **dài hơn** nhưng làm rõ được ba quy tắc và nơi chúng liên hệ với nhau. Người đọc có thể hỏi ngay: "Vì sao nhánh không đủ giảm giá lại không tính phí giao nhanh?" Đó là tiến bộ về **khả năng quan sát và thảo luận**, không phải bằng chứng rằng hành vi cũ đã đúng.

Nếu yêu cầu nghiệp vụ là *mọi đơn giao nhanh đều phải trả phí*, sau khi xác nhận với người sở hữu nghiệp vụ, hãy thực hiện **một thay đổi chức năng riêng** để chuyển việc tính phí ra ngoài điều kiện giảm giá; đồng thời cập nhật test. Không nên gộp thay đổi quy tắc đó vào commit chỉ mang nhãn "Extract Method".

### 3.2. Characterization tests khóa hành vi hiện tại

Ví dụ test Vitest cho phiên bản đã tổ chức lại (giả sử export từ \`cart-pricing.ts\`):

~~~ts
import { describe, expect, it } from "vitest";
import { totalDueCents } from "./cart-pricing";

describe("giữ hành vi tính tiền hiện tại", () => {
  it("tính chiết khấu VIP và phí giao nhanh khi đủ ngưỡng", () => {
    const cart = {
      lines: [{ unitPriceCents: 10_000, quantity: 1 }],
      expedited: true,
    } as const;
    expect(
      totalDueCents(cart, { active: true, tier: "vip" })
    ).toBe(9_799); // 8500 + 1299
  });

  it("dùng tỷ lệ khách tiêu chuẩn khi đủ ngưỡng", () => {
    const cart = {
      lines: [{ unitPriceCents: 10_000, quantity: 1 }],
      expedited: false,
    } as const;
    expect(
      totalDueCents(cart, { active: true, tier: "standard" })
    ).toBe(9_500);
  });

  it("giữ nhánh cũ dưới ngưỡng dù chọn giao nhanh", () => {
    const cart = {
      lines: [{ unitPriceCents: 9_999, quantity: 1 }],
      expedited: true,
    } as const;
    expect(
      totalDueCents(cart, { active: true, tier: "vip" })
    ).toBe(9_999);
  });

  it("giữ nhánh cũ với tài khoản chưa hoạt động", () => {
    const cart = {
      lines: [{ unitPriceCents: 10_000, quantity: 1 }],
      expedited: true,
    } as const;
    expect(
      totalDueCents(cart, { active: false, tier: "vip" })
    ).toBe(10_000);
  });
});
~~~

Những test này là **characterization tests**: ghi nhận hành vi đang có để phát hiện hồi quy khi tổ chức lại mã. Chúng **không tự chứng minh** nghiệp vụ muốn phí giao nhanh bị bỏ qua ở hai nhánh cuối. Test đặc tả đúng phải đến từ hợp đồng/yêu cầu đã xác nhận. Trong thực tế, nên bổ sung test tại các ngưỡng 9.999 và 10.000, giỏ rỗng, số tiền lẻ, số lượng lớn, hành vi lỗi và tích hợp thanh toán nếu có.

**Điểm mấu chốt:** một hàm ngắn có thể cần được **khai triển, đặt tên, tách trách nhiệm** để người đọc nhìn thấy ý định. Số dòng tăng lên có thể là kết quả tốt.

## 4. Điều gì khiến một hàm khó hiểu, bất kể chiều dài?

### 4.1. Nhánh lồng nhau và trạng thái phải nhớ

Ví dụ khó đọc vì phải giữ nhiều điều kiện cùng lúc:

~~~ts
function canRefund(order: Order, user: User): boolean {
  if (order.isPaid) {
    if (!order.isShipped) {
      if (user.isOwner || user.isSupport) {
        if (!order.hasOpenDispute) return true;
      }
    }
  }
  return false;
}
~~~

Nếu các điều kiện đều là tiền điều kiện độc lập, **guard clauses** giúp làm rõ nhánh bị từ chối:

~~~ts
function canRefund(order: Order, user: User): boolean {
  if (!order.isPaid) return false;
  if (order.isShipped) return false;
  if (!user.isOwner && !user.isSupport) return false;
  if (order.hasOpenDispute) return false;
  return true;
}
~~~

Hai đoạn chỉ mang tính minh họa; \`Order\` và \`User\` cần được định nghĩa theo hệ thống thực. Ở đây, những điều kiện đơn giản hơn **không tự làm thay đổi hợp đồng**. Với code thật, phải xét cả tác dụng phụ trong điều kiện và thứ tự đánh giá: đổi vị trí các phép gọi có tác dụng phụ có thể làm thay đổi hành vi.

### 4.2. Nhảy nhiều tầng trừu tượng

Hàm mở đầu bằng "xử lý thanh toán" nhưng giữa chừng dựng chuỗi SQL, định dạng JSON, quyết định phí, ghi log và gọi mạng có thể khó theo dõi ngay cả khi chỉ 20 dòng. Vấn đề không nằm ở số câu lệnh mà ở **mức trừu tượng không nhất quán**.

Ví dụ thiết kế đáng xem lại:

~~~ts
async function completeOrder(order: Order) {
  const fee = order.vip ? order.total * 0.05 : 0;
  const sql = "UPDATE orders SET total = ? WHERE id = ?";
  await db.execute(sql, [order.total + fee, order.id]);
  await paymentClient.charge(order.id, order.total + fee);
  console.log(JSON.stringify({ id: order.id, fee }));
}
~~~

Hàm vừa chứa chính sách phí, vừa truy cập dữ liệu, gọi cổng thanh toán và xuất log. Mỗi phần có thể thay đổi vì một lý do khác nhau. Chỉ **Extract Method** để giấu SQL vào một hàm khác có thể làm mã trông gọn hơn mà chưa giải quyết câu hỏi về tính nhất quán giữa database và charge. Cần xem ranh giới giao dịch, xử lý thất bại, idempotency và cách phân trách nhiệm thật sự.

### 4.3. Biến đổi dữ liệu không có tên

Các chuỗi \`map(...).filter(...).reduce(...)\` có thể rất rõ nếu ngắn và tên tốt; nhưng lồng nhiều callback, coercion và toán tử điều kiện có thể đẩy công sức sang người đọc. Thay vì đo số dòng, hãy tự hỏi người mới có gọi tên được **đầu vào, bước chuyển đổi và đầu ra** mà không phải dựng lại toàn bộ biểu thức trong đầu hay không.

### 4.4. Hiệu ứng phụ và tri thức ẩn

Hàm ngắn gọi \`getPrice()\` tưởng như vô hại, nhưng \`getPrice()\` có thể ghi cache, gọi mạng hoặc thay đổi trạng thái. Cần truy vết nếu tên và hợp đồng không thể hiện việc đó. Tương tự, một hàm 3 dòng nhưng phụ thuộc vào biến toàn cục, cấu hình môi trường và thứ tự gọi có thể rất khó kiểm thử.

### 4.5. Các hằng số hoặc mã cờ không diễn đạt miền nghiệp vụ

Viết \`if (type === 3 && flags & 8)\` ít dòng, nhưng người đọc phải biết ý nghĩa của \`3\` và bit \`8\`. Dùng enum, cấu trúc dữ liệu hay hàm predicate có tên rõ thường giúp diễn đạt hợp đồng. Tuy nhiên, không nên tạo một hệ thống class/registry chỉ để thay hai hằng số.

## 5. Vì sao chia nhỏ mọi hàm có thể phản tác dụng?

Lấy một quy trình tuần tự dễ hiểu rồi tách thành các helper mơ hồ sẽ tạo **indirection**: người đọc phải đi qua nhiều lời gọi để xác định một việc đơn giản.

~~~ts
function createReport(data: Data): Report {
  const x = phase1(data);
  const y = phase2(x);
  return phase3(y);
}
~~~

Nếu \`phase1\`, \`phase2\`, \`phase3\` chỉ dời ba câu lệnh sang các file khác, không có tên miền nghiệp vụ hay trách nhiệm riêng, abstraction mới **che mất ý nghĩa** thay vì làm rõ. Một số dấu hiệu trích xuất quá mức:

- Hàm con chỉ chuyển tiếp mọi tham số hoặc trả ngay kết quả của lời gọi khác mà không nêu thêm ý nghĩa.
- Mỗi thay đổi buộc người sửa nhảy giữa nhiều file để theo dõi một luồng tuyến tính.
- Tên \`helper\`, \`process\`, \`executeStep\` không giúp hiểu quy tắc.
- Các hàm phụ phụ thuộc chặt vào hàng loạt biến trạng thái bên ngoài, buộc truyền nhiều tham số hoặc tạo object tạm vô nghĩa.
- Việc tách làm phát sinh thêm shared mutable state hay các callback khó kiểm soát.

Ngược lại, **Extract Method/Extract Function** có ích khi một khối có thể mang tên mô tả ý định, giảm số thông tin người gọi phải giữ hoặc cô lập một trách nhiệm có thể kiểm thử riêng.

Hãy hỏi: *Sau khi tách, người đọc hiểu hàm ở cấp cao nhanh hơn không, và khi cần chi tiết họ có tìm thấy nơi sở hữu rõ ràng không?*

## 6. Đánh giá bằng ngữ cảnh, test và chỉ số

Không có ngưỡng **N dòng** áp dụng đúng cho mọi ngôn ngữ, dự án và mức độ phức tạp. Static analysis có thể cảnh báo phương thức dài, nhưng nên xem đó là **điểm bắt đầu**.

| Dữ kiện | Giúp tìm ra điều gì? | Hạn chế |
| --- | --- | --- |
| **Lines of code / số câu lệnh** | Hàm nào có khối lượng mã lớn đáng đọc lại? | Format, ngôn ngữ và code sinh tự động ảnh hưởng mạnh; không đo độ khó hiểu trực tiếp |
| **Cyclomatic complexity** | Có bao nhiêu nhánh quyết định làm tăng đường đi độc lập? | Hai hàm có độ phức tạp như nhau vẫn có thể rất khác về khả năng đọc |
| **Cognitive complexity** | Có bao nhiêu mức lồng nhau và cấu trúc điều khiển khó theo dõi theo quy tắc công cụ? | Là heuristic, không hiểu hết ý nghĩa nghiệp vụ hoặc tính đúng đắn |
| **Độ gắn kết trách nhiệm** | Những bước trong hàm có cùng lý do thay đổi không? | Cần đọc ngữ cảnh nghiệp vụ; khó đo bằng một con số |
| **Code churn và lịch sử PR** | Hàm có thay đổi thường xuyên, bị sửa đi sửa lại, thường gây lỗi không? | Phụ thuộc giai đoạn sản phẩm; file ít thay đổi vẫn có thể rủi ro cao |
| **Test hành vi và test tích hợp** | Có an toàn khi tách hay thay đổi cấu trúc không? | Coverage cao không bảo đảm assertion đủ mạnh; test có thể xác nhận nhầm hành vi cũ |
| **Thời gian review/số lỗi hồi quy** | Người phát triển có thật sự trả chi phí hiểu và sửa hàm không? | Bị ảnh hưởng bởi quy trình, kỹ năng, độ khó của yêu cầu, không chỉ thiết kế |

### 6.1. So sánh hai hàm cùng độ dài

Giả sử hai hàm đều khoảng 45 dòng:

- **Hàm A:** 5 bước liên tiếp, tên rõ, ít nhánh, dữ liệu cục bộ, không I/O và chỉ một lý do thay đổi.
- **Hàm B:** nhiều điều kiện lồng, biến toàn cục, thay đổi trạng thái ở giữa, vừa tính phí vừa gọi mạng, nhiều nhánh thiếu test.

Chỉ số LOC gần bằng nhau. Nhưng B có thể có **tải nhận thức**, số tình huống cần test và rủi ro thay đổi lớn hơn nhiều. Việc refactor B vì các nguyên nhân này có cơ sở rõ hơn so với tách A chỉ để vượt qua ngưỡng số dòng.

### 6.2. So sánh hai hàm khác độ dài

Hàm A dài 80 dòng nhưng đọc được như một checklist của quy trình chuẩn, có test phù hợp, ít thay đổi. Hàm B dài 12 dòng nhưng được sửa hàng tuần; mỗi lần thêm một điều kiện vào nested ternary gây lỗi ở trường hợp biên.

Nếu mục tiêu là giảm lỗi và tốc độ sửa cho đợt phát hành tới, có thể ưu tiên B. Tuy nhiên, nếu A thuộc đường thanh toán có mức độ hậu quả cao, thiếu bảo đảm khi thất bại, vẫn phải đánh giá kỹ A dù lịch sử sửa ít. **Tần suất thay đổi và mức nghiêm trọng khi có lỗi phải được cân nhắc cùng nhau.**

### 6.3. Đọc lịch sử để kiểm tra giả thuyết

Khi nghi ngờ Long Method, thử đọc một vài PR gần đây liên quan tới hàm:

1. Có nhiều yêu cầu không liên quan buộc sửa cùng một hàm không?
2. Phần code sửa thuộc cùng một quy tắc hay nhiều trách nhiệm bị trộn?
3. Có lỗi hồi quy ở nhánh khác sau mỗi lần sửa không?
4. Review có phải giải thích quá nhiều biến tạm, điều kiện ẩn hoặc tác dụng phụ không?
5. Test có mô tả được hành vi ở cấp nghiệp vụ, hay chỉ kiểm tra implementation chi tiết?

Các câu trả lời này quan trọng hơn việc cố giảm số dòng bằng mọi giá.

## 7. Quy trình refactoring có chủ đích

~~~mermaid
flowchart TD
    A["Nhận diện hàm dài hoặc hàm khó hiểu"] --> B["Xác định mục tiêu và lý do thay đổi"]
    B --> C["Đọc luồng điều khiển, dữ liệu, tác dụng phụ và người gọi"]
    C --> D["Kiểm tra lịch sử lỗi/PR, chỉ số và test hiện có"]
    D --> E{"Vấn đề chính là gì?"}
    E -- "Tên và biểu thức mơ hồ" --> F["Rename, Introduce Explaining Variable, đơn giản điều kiện"]
    E -- "Một khối có mục tiêu riêng" --> G["Extract Function/Method có tên nghiệp vụ"]
    E -- "Nhiều trách nhiệm độc lập" --> H["Tách ranh giới, cân nhắc Extract Class/Move Method"]
    E -- "Chỉ dài nhưng rõ" --> I["Giữ nguyên, theo dõi khi có nhu cầu"]
    F --> J["Chạy test hành vi và kiểm tra ràng buộc"]
    G --> J
    H --> J
    J --> K{"Dễ hiểu hơn và giữ hành vi?"}
    K -- "Có" --> L["Review và hoàn tất"]
    K -- "Chưa" --> M["Điều chỉnh hoặc hoàn tác"]
~~~

Quy trình thực hành:

**Bước 1 — Mô tả trở ngại cụ thể.** Ví dụ: "Mỗi lần đổi quy tắc phí giao nhanh phải sửa hai điều kiện trong một biểu thức khó đọc", thay vì "hàm này 70 dòng".

**Bước 2 — Khóa hợp đồng trước khi sửa.** Xác định đầu vào, đầu ra, điều kiện biên, lỗi, tác dụng phụ, thứ tự gọi và các hành vi mà bên sử dụng dựa vào. Nếu thiếu test, bổ sung characterization tests để ghi nhận hành vi hiện có và đánh dấu những chỗ cần hỏi nghiệp vụ.

**Bước 3 — Chọn can thiệp nhỏ nhất giải quyết nguyên nhân.**

| Vấn đề gốc | Kỹ thuật cân nhắc | Giới hạn cần chú ý |
| --- | --- | --- |
| Tên biến khó hiểu, magic number | Rename Variable, Replace Magic Number with Constant | Hằng số phải mang đúng ý nghĩa, không thay đổi đơn vị hoặc công thức |
| Điều kiện lồng sâu, nhiều phủ định | Guard Clauses, Decompose Conditional | Giữ thứ tự đánh giá nếu biểu thức có tác dụng phụ |
| Biểu thức nén nhiều bước | Introduce Explaining Variable, Extract Function | Tên biến và hàm phải giải thích ý định, không chỉ đánh số bước |
| Một khối tính toán thuần trong quy trình | Extract Function/Method | Tránh truyền hàng chục biến hoặc sinh shared mutable state |
| Hàm có nhiều lý do thay đổi | Extract Class/Move Method, phân lại trách nhiệm | Cần xem quyền sở hữu dữ liệu, hướng phụ thuộc và caller |
| Nhiều quy tắc bị sao chép giữa các hàm | Trích quy tắc chung sau khi xác nhận cùng semantics | Không gộp hai chính sách cần phát triển độc lập |

**Bước 4 — Tách refactor với sửa chức năng.** Đợt refactor nhằm giữ hành vi. Nếu phát hiện bug nghiệp vụ, ghi nhận và xử lý riêng với test đặc tả phù hợp.

**Bước 5 — Đọc lại ở cả hai cấp.** Ở hàm điều phối, có thể trả lời "làm gì" nhanh không? Ở hàm con, có xác định được "làm như thế nào" mà không truy ra quá nhiều phụ thuộc không?

**Bước 6 — Kiểm chứng sau sửa.** Chạy test đơn vị, tích hợp, phân tích tĩnh cần thiết. Nếu có giới hạn latency/throughput hoặc bộ nhớ, đo lại trên tải đại diện. So sánh mức khó thay đổi và độ rõ của review, không chỉ tổng số dòng.

## 8. Những bẫy thường gặp

**Bẫy 1: "Hàm dưới 20 dòng là tốt."** Hàm 10 dòng có thể chứa nested ternary, I/O và nhiều lý do thay đổi. Ngưỡng chiều dài chỉ là một bộ lọc.

**Bẫy 2: "Tách thành nhiều hàm nhỏ thì chắc chắn dễ đọc."** Hàm con tên mơ hồ và nhiều tầng gián tiếp khiến luồng tổng thể khó theo dõi. Mỗi lần tách cần mang lại ý nghĩa hoặc ranh giới trách nhiệm.

**Bẫy 3: "Giảm cyclomatic complexity là đủ."** Có thể dời nhánh vào các helper mà không giảm tổng độ khó hiểu; cũng có thể tạo abstraction khó debug hơn. Cần đọc cả đường đi xuyên qua các lời gọi.

**Bẫy 4: "Một hàm dài chạy đúng nên không cần xem."** Đúng hôm nay không có nghĩa sẽ dễ sửa khi quy tắc thay đổi. Nếu hàm thường phát sinh lỗi hoặc kết hợp nhiều trách nhiệm, vẫn đáng chẩn đoán dù test đang xanh.

**Bẫy 5: "Hàm ngắn nhìn sai thì sửa luôn logic."** Khi phát hiện hành vi bất thường trong quá trình refactor, phải xác nhận quy tắc và viết test kỳ vọng trước khi đổi chức năng.

**Bẫy 6: "Static analysis báo Long Method là phải sửa."** Công cụ không biết đầy đủ ngữ cảnh miền nghiệp vụ, mã sinh, giao thức hoặc đoạn mã tối ưu hiệu năng. Cần kiểm tra tác động cụ thể và chi phí của việc thay đổi.

## 9. Bài tập thực hành

### Tình huống 1: một quy trình nhập dữ liệu 90 dòng

Hàm đọc file CSV, kiểm tra header, chuẩn hóa từng trường, phân loại lỗi, tạo danh sách kết quả và trả báo cáo. Các pha được đặt tên rõ bằng comment, test đủ các ca và không gọi dịch vụ ngoài. Trong sáu tháng gần đây, nhóm chỉ phải sửa một quy tắc về định dạng ngày.

**Câu hỏi:** có cần tách ngay chỉ vì 90 dòng?

**Gợi ý:** chưa đủ cơ sở. Hãy hỏi liệu kiểm tra header, chuẩn hóa và báo lỗi có các lý do thay đổi độc lập hay không; phần nào khó test hoặc khó review; có lời gọi ngoài/tác dụng phụ ẩn không. Nếu một pha trở nên phức tạp, Extract Function cho đúng pha ấy. Nếu quy trình hiện đọc được từ đầu đến cuối và an toàn, có thể giữ nguyên.

### Tình huống 2: hàm một biểu thức

~~~ts
const eligible = (u: User, o: Order) =>
  u.a && !o.x && (o.v > 5000 || u.t === 2) && !u.b;
~~~

**Câu hỏi:** chỉ một dòng thì có gì khó bảo trì?

**Gợi ý:** tên trường \`a\`, \`x\`, \`v\`, \`t\`, \`b\` không nói ý nghĩa; ngưỡng \`5000\` và mã loại \`2\` không có tên; điều kiện đủ tư cách bị nén vào biểu thức. Nên xác nhận ngữ nghĩa các trường, dùng tên miền nghiệp vụ, named predicates nếu chúng thực sự biểu diễn những quy tắc độc lập và test tại các trường hợp ranh giới. Không thể biết business rule đúng chỉ từ biểu thức này.

### Tình huống 3: đã tách nhưng review chậm hơn

Nhóm tách hàm xử lý 35 dòng thành 12 helper, mỗi helper chỉ 1–3 dòng và được chuyển sang ba file khác nhau. Các PR sửa lỗi sau đó phải lần theo nhiều lời gọi hơn trước, nhiều helper truyền chung một object trạng thái có thể thay đổi.

**Câu hỏi:** chất lượng đã cải thiện vì hàm đầu chỉ còn 6 dòng chưa?

**Gợi ý:** chưa thể kết luận. Số dòng đầu hàm giảm nhưng độ phân tán và phụ thuộc trạng thái tăng. Có thể gộp lại các helper quá nhỏ, giữ những ranh giới có ý nghĩa nghiệp vụ và tránh shared mutable state không cần thiết.

### Tình huống 4: hàm ngắn nhiều lỗi hồi quy

Một hàm 12 dòng tính chính sách ưu đãi, được sửa hằng tuần. Lịch sử có ba bug do thứ tự ưu tiên giữa khuyến mại và phí giao hàng. Unit test chỉ kiểm tra một trường hợp khách VIP.

**Câu hỏi:** ưu tiên cải thiện điều gì trước?

**Gợi ý:** viết bảng quyết định/ca biên thể hiện thứ tự quy tắc, bổ sung test cho tổ hợp quan trọng, sau đó đặt tên và tách các điều kiện có ý nghĩa. Xác nhận quy tắc nghiệp vụ trước khi đổi phép tính. Đây có thể là điểm ưu tiên cao hơn một hàm dài nhưng ổn định, dễ đọc và có test tốt.

## 10. Checklist khi review Long Method

- [ ] Đã xác định **hàm chịu trách nhiệm cho kết quả gì** bằng một câu rõ ràng.
- [ ] Đã xem các bước có **cùng lý do thay đổi** hay đang trộn nhiều trách nhiệm.
- [ ] Đã đánh giá **luồng điều khiển, mức lồng, tên gọi, trạng thái và tác dụng phụ**, không chỉ LOC.
- [ ] Đã kiểm tra **lịch sử thay đổi, lỗi hồi quy và trải nghiệm review/debug** của hàm.
- [ ] Đã đặt câu hỏi liệu việc trích xuất có **giúp diễn đạt ý định** hay chỉ làm người đọc nhảy file.
- [ ] Đã phân biệt **hành vi hiện tại** với **hành vi đúng theo yêu cầu nghiệp vụ**.
- [ ] Đã có test cho các điều kiện và ca biên quan trọng trước/sau refactoring.
- [ ] Đã đánh giá ràng buộc tương thích và hiệu năng nếu có.
- [ ] Đã chọn kỹ thuật nhỏ nhất thực sự xử lý nguyên nhân gây khó hiểu.

### Ghi nhớ

**Một hàm dễ hiểu là hàm giúp người đọc nhận ra ý định, lần theo dữ liệu, xác định điều kiện và dự đoán tác dụng phụ với ít gánh nặng nhận thức.** Độ dài có thể gợi ý nơi cần kiểm tra, nhưng không thay thế đánh giá về cấu trúc và trách nhiệm. Có lúc nên tách hàm dài; có lúc nên *viết dài hơn* để khai triển một hàm ngắn khó hiểu. Hãy để ngữ cảnh, test và chi phí thay đổi quyết định refactoring, thay vì ép mọi hàm vào một giới hạn số dòng.
