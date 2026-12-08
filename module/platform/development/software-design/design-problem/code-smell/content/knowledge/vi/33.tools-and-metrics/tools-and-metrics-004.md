# Đánh giá độ phức tạp nhánh và độ khó theo dõi luồng điều khiển

Một hàm tính phí giao hàng có vài điều kiện theo quốc gia, hạng khách hàng, trạng thái tài khoản và tổng đơn. Khi thêm chính sách mới, người sửa phải lần theo nhiều nhánh lồng nhau để biết điều kiện nào được ưu tiên. Test hiện tại vẫn xanh, nhưng reviewer khó xác định đã bao phủ trường hợp khách hàng GOLD ở nước ngoài và đơn đủ ngưỡng miễn phí hay chưa.

Để đánh giá vấn đề này, ta cần nhìn vào **độ phức tạp nhánh (branch complexity)** và **độ khó theo dõi luồng điều khiển (control-flow complexity)**. Các chỉ số như **Cyclomatic Complexity**, **Cognitive Complexity**, **NPath Complexity**, độ sâu lồng nhau và branch coverage giúp mô tả những khía cạnh khác nhau của mã. Chúng là tín hiệu để đặt câu hỏi và chọn nơi kiểm tra sâu hơn; không phải điểm số tự động quyết định code tốt hay xấu.

Một hàm có nhiều nhánh có thể đang biểu diễn một quy tắc nghiệp vụ thực sự phức tạp. Ngược lại, một hàm chỉ có vài nhánh nhưng phụ thuộc vào trạng thái toàn cục, side effect và thứ tự gọi khó hiểu vẫn có thể rất khó bảo trì. Vì vậy, cần kết hợp số đo với cách đọc code, ví dụ đầu vào, test, lịch sử thay đổi và kiến thức nghiệp vụ.

Bài thuộc chương **Công cụ và chỉ số** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module học nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào việc dùng chỉ số để đánh giá nhánh và luồng điều khiển, sau đó quyết định có cần đơn giản hóa hay không.

## 1. Luồng điều khiển và nhánh là gì?

**Luồng điều khiển (control flow)** mô tả thứ tự mà chương trình có thể thực hiện các câu lệnh. Luồng có thể đi thẳng, rẽ nhánh, lặp, thoát sớm hoặc xử lý ngoại lệ.

~~~text
             Bắt đầu
                |
                v
          Đơn có hàng?
            /      \
          Không     Có
           |        |
           v        v
         Phí 0    Chọn quốc gia
                    /    \
                  VN     Khác
                  |       |
                  v       v
              Chọn hạng khách hàng
                    |
                    v
                Trả phí
~~~

Một **nhánh (branch)** là một lựa chọn trong luồng, thường xuất phát từ if/else, switch/case, toán tử điều kiện hoặc điều kiện lặp. Một nhánh có thể chứa thêm nhánh khác, tạo thành nhiều đường đi có thể.

### 1.1. Ba khái niệm không nên đánh đồng

- **Decision point:** một điểm trong code đưa ra quyết định, chẳng hạn if hoặc case.
- **Execution path:** một chuỗi lựa chọn cụ thể từ điểm vào đến điểm thoát.
- **Branch coverage:** tỷ lệ các nhánh/đích của quyết định đã được thực thi trong test.

Một hàm có 5 decision point không có nghĩa chỉ có 5 đường chạy. Các lựa chọn có thể kết hợp, lồng nhau hoặc lặp nhiều lần. Ngược lại, branch coverage 100% cũng không chứng minh mọi tổ hợp đầu vào đã được kiểm tra.

## 2. Cyclomatic Complexity đo điều gì?

**Cyclomatic Complexity (CC)**, thường gắn với phương pháp của Thomas McCabe, ước lượng số đường đi độc lập tuyến tính trong đồ thị luồng điều khiển của một hàm hoặc chương trình. Với một đồ thị liên thông đơn giản, công thức thường được trình bày:

\[
M = E - N + 2P
\]

Trong đó:

- **E:** số cạnh (edge) của control-flow graph.
- **N:** số nút (node).
- **P:** số thành phần liên thông của đồ thị; với một hàm thông thường P = 1.

Trong cách đếm phổ biến cho một hàm đơn giản, có thể bắt đầu từ **1**, rồi cộng thêm các điểm quyết định như if, else if, vòng lặp, case và catch. Cách đếm chính xác phụ thuộc công cụ và biến thể của metric; một số công cụ tính thêm điều kiện logic trong biểu thức ghép.

### 2.1. Ví dụ đếm decision point

~~~ts
function shippingFee(
  country: "VN" | "OTHER",
  tier: "GOLD" | "SILVER" | "STANDARD"
): number {
  if (country === "VN") {
    if (tier === "GOLD") return 0;
    if (tier === "SILVER") return 20_000;
    return 50_000;
  }

  if (tier === "GOLD") return 80_000;
  if (tier === "SILVER") return 100_000;
  return 120_000;
}
~~~

Nếu dùng cách đếm đơn giản **1 + số điểm quyết định**, hàm có 5 if, nên CC là **6**. Đây là phép đếm minh họa cho phiên bản code này; công cụ có thể hiển thị khác nếu nó tính biểu thức logic, switch, exception hoặc cấu trúc khác theo quy ước riêng.

CC giúp trả lời câu hỏi: **có bao nhiêu đường đi độc lập tối thiểu cần xem xét để kiểm tra cấu trúc điều khiển?** Nó không nói đường nào quan trọng về nghiệp vụ, không cho biết mỗi nhánh có bao nhiêu dữ liệu biên và cũng không đo trực tiếp mức dễ hiểu của code.

### 2.2. CC không phải số lượng test bắt buộc

CC = 6 không có nghĩa chính xác cần 6 test. Một test có thể thực thi nhiều nhánh, nhưng một số tổ hợp chỉ xuất hiện khi điều kiện được kết hợp theo cách cụ thể. Số test cần thiết phụ thuộc:

- Các điều kiện đầu vào và miền giá trị.
- Các nhánh có loại trừ nhau hay có thể kết hợp.
- Các boundary value và lỗi cần bảo vệ.
- Những invariant, side effect và hợp đồng phải kiểm tra.
- Mức rủi ro của từng nhánh.

Hãy dùng CC để **ước lượng cấu trúc**, sau đó thiết kế test từ quy tắc nghiệp vụ và các rủi ro thực tế.

## 3. Cognitive Complexity đo điều gì?

**Cognitive Complexity** (được phổ biến trong SonarSource) hướng đến việc ước lượng mức khó đọc và khó hiểu của luồng điều khiển đối với con người. Nó thường tăng khi code có:

- Cấu trúc điều khiển làm ngắt luồng tuyến tính: if, for, while, catch, switch theo quy tắc của công cụ.
- Cấu trúc lồng nhau, khiến người đọc phải nhớ thêm ngữ cảnh.
- Một số chuỗi toán tử logic phức tạp hoặc chuyển luồng như break/continue có nhãn.

Một điểm khác biệt quan trọng: **độ lồng nhau có thể làm Cognitive Complexity tăng mạnh hơn Cyclomatic Complexity**. Hai hàm có cùng số decision point nhưng một hàm có các guard clause ở đầu, hàm kia lồng 4 tầng, có thể có cảm giác đọc rất khác nhau.

### 3.1. So sánh hai cách viết

~~~ts
type Order = Readonly<{
  items: readonly unknown[];
  customer: Readonly<{ active: boolean }>;
  address: object | null;
}>;

function canShipNested(order: Order | null): boolean {
  if (order !== null) {
    if (order.items.length > 0) {
      if (order.customer.active) {
        if (order.address !== null) {
          return true;
        }
      }
    }
  }
  return false;
}

function canShipWithGuards(order: Order | null): boolean {
  if (order === null) return false;
  if (order.items.length === 0) return false;
  if (!order.customer.active) return false;
  if (order.address === null) return false;
  return true;
}
~~~

Hai hàm thể hiện cùng chuỗi điều kiện trong giả định Order hợp lệ. Cách thứ hai làm rõ từng lý do từ chối và giảm độ sâu lồng nhau. Tùy quy tắc metric, số quyết định vẫn tương tự, trong khi Cognitive Complexity thường thấp hơn do giảm nesting.

**Guard clause không phải lúc nào cũng tốt hơn.** Nếu nhiều nhánh cần một cleanup chung, transaction hoặc tài nguyên phải đóng đúng một lần, thoát sớm có thể làm logic giải phóng khó theo dõi. Hãy xem cả try/finally, resource lifetime và side effect trước khi thay.

## 4. NPath Complexity và số đường đi có thể tăng nhanh

**NPath Complexity** ước lượng số đường thực thi có thể đi qua một hàm, dựa trên cách kết hợp các nhánh. Khác với CC, NPath thường tăng theo tích khi các decision độc lập nối tiếp nhau.

Ví dụ có ba điều kiện độc lập, mỗi điều kiện có hai kết quả:

~~~text
Điều kiện A: true / false  -> 2 khả năng
Điều kiện B: true / false  -> 2 khả năng
Điều kiện C: true / false  -> 2 khả năng

Tổ hợp tối đa: 2 x 2 x 2 = 8
~~~

Với n điều kiện Boolean độc lập có hai kết quả, số tổ hợp tối đa là 2^n. Nhưng chương trình thực tế có thể loại trừ nhiều tổ hợp, một số nhánh không thể đạt tới, và vòng lặp tạo ra vô số chuỗi thực thi nếu không giới hạn số lần lặp. Vì vậy, đây là mô hình để hiểu **path explosion**, không phải cách đếm chính xác mọi chương trình.

### 4.1. CC và NPath khác nhau ra sao?

| Chỉ số | Tập trung vào | Dùng để hỏi |
| --- | --- | --- |
| **Cyclomatic Complexity** | Số đường đi độc lập tuyến tính | Cấu trúc có bao nhiêu điểm quyết định độc lập? |
| **Cognitive Complexity** | Nỗ lực theo dõi và hiểu luồng | Người đọc phải giữ bao nhiêu ngữ cảnh lồng nhau? |
| **NPath Complexity** | Số đường đi có thể theo mô hình của công cụ | Các tổ hợp nhánh có tăng quá nhanh không? |
| **Nesting depth** | Độ sâu cấu trúc lồng nhau | Có thể đọc một quyết định mà không phải nhớ nhiều tầng không? |
| **Branch coverage** | Nhánh đã được thực thi trong test | Test đã đi qua cả đích true/false cần thiết chưa? |

Không nên chọn một chỉ số duy nhất rồi bỏ qua các chỉ số còn lại. CC thấp nhưng một biểu thức Boolean dài, nhiều side effect và state ẩn vẫn có thể khó hiểu; NPath cao có thể phản ánh nhiều tổ hợp hợp lệ của một quy tắc thật sự phức tạp.

## 5. Đọc độ phức tạp trong ngữ cảnh nghiệp vụ

Trước khi kết luận một hàm quá phức tạp, hãy hỏi:

1. Các nhánh đại diện cho **quy tắc nghiệp vụ riêng** hay chỉ là cách viết vòng vèo?
2. Có nhánh nào lặp cùng hành vi và có thể thay bằng một bảng quyết định?
3. Có điều kiện nào phụ thuộc vào state bên ngoài hoặc thứ tự gọi?
4. Những trường hợp nào không thể xảy ra theo invariant của domain?
5. Các nhánh có cùng owner và cùng lý do thay đổi không?
6. Có thể đặt tên cho từng quyết định bằng một hàm nhỏ có nghĩa không?
7. Test có xác nhận hành vi quan sát được ở các boundary quan trọng không?

Ví dụ, quy tắc thuế theo quốc gia có thể có nhiều nhánh vì luật thực sự khác nhau. Chuyển hết thành một công thức chung để CC giảm có thể làm mất semantics. Trong trường hợp đó, **tách policy theo jurisdiction có tên** có thể giúp hiểu rõ hơn dù tổng số nhánh toàn module không giảm.

## 6. Trước refactoring: nhánh lồng nhau và điều kiện trùng lặp

Xét hàm TypeScript sau. Các mức phí là **dữ liệu minh họa**, không phải chính sách thực tế:

~~~ts
type Country = "VN" | "OTHER";
type CustomerTier = "GOLD" | "SILVER" | "STANDARD";

type ShippingOrder = Readonly<{
  itemCount: number;
  totalVnd: number;
}>;

type ShippingCustomer = Readonly<{
  active: boolean;
  tier: CustomerTier;
}>;

type ShippingDestination = Readonly<{
  country: Country;
}>;

function calculateShippingFee(
  order: ShippingOrder,
  customer: ShippingCustomer,
  destination: ShippingDestination
): number {
  let fee = 0;

  if (order.itemCount > 0) {
    if (destination.country === "VN") {
      if (customer.tier === "GOLD") {
        fee = 0;
      } else if (customer.tier === "SILVER") {
        fee = 20_000;
      } else {
        fee = 50_000;
      }
    } else {
      if (customer.tier === "GOLD") {
        fee = 80_000;
      } else if (customer.tier === "SILVER") {
        fee = 100_000;
      } else {
        fee = 120_000;
      }
    }
  }

  if (order.totalVnd >= 1_000_000 && customer.active) {
    fee = 0;
  }

  return fee;
}
~~~

### 6.1. Đặc tả hành vi trước khi thay code

- Nếu itemCount bằng 0, phí bằng 0.
- Nếu có hàng và giao trong VN: GOLD = 0, SILVER = 20.000, STANDARD = 50.000 VND.
- Nếu có hàng và giao ngoài VN: GOLD = 80.000, SILVER = 100.000, STANDARD = 120.000 VND.
- Nếu tổng đơn từ 1.000.000 VND trở lên **và** khách hàng active, miễn phí giao hàng, kể cả khi phí theo tier khác 0.
- itemCount là số nguyên an toàn không âm; totalVnd là số nguyên VND không âm. Các enum country/tier chỉ nhận các giá trị đã khai báo.
- Các giá trị đầu vào đã được chuẩn hóa theo tiền điều kiện của ví dụ; hàm không thực hiện I/O.

Việc viết đặc tả trước giúp phân biệt refactoring với thay đổi nghiệp vụ. Nếu thay ngưỡng hoặc đổi thứ tự ưu tiên miễn phí, đó là thay đổi behavior cần review riêng.

### 6.2. Đánh giá các tín hiệu

- Hàm có nhánh theo itemCount, country, tier và ngưỡng đơn.
- Phần chọn tier lặp lại ở hai khu vực theo country.
- Cấu trúc lồng nhau khiến người đọc phải nhớ country trước khi hiểu tier.
- Điều kiện miễn phí ở cuối có thể ghi đè kết quả trước đó; thứ tự này là một phần behavior.
- Tổ hợp country x tier x active x threshold cần test theo quy tắc, không chỉ một happy path.

CC cho biết số decision point; Cognitive Complexity phản ánh nesting và cấu trúc; NPath hoặc phân tích tổ hợp giúp phát hiện số trường hợp cần cân nhắc. Chưa có metric nào tự cho biết nhánh miễn phí cuối có phải ưu tiên đúng theo nghiệp vụ hay không.

## 7. Sau refactoring: bảng quyết định và guard clause

Trong ví dụ này, phí cơ bản phụ thuộc vào hai chiều **country** và **tier**. Có thể biểu diễn thành bảng dữ liệu có kiểu rõ, sau đó áp dụng điều kiện miễn phí ở một nơi:

~~~ts
type Country = "VN" | "OTHER";
type CustomerTier = "GOLD" | "SILVER" | "STANDARD";

type ShippingOrder = Readonly<{
  itemCount: number;
  totalVnd: number;
}>;

type ShippingCustomer = Readonly<{
  active: boolean;
  tier: CustomerTier;
}>;

type ShippingDestination = Readonly<{
  country: Country;
}>;

const shippingRates: Record<
  Country,
  Record<CustomerTier, number>
> = {
  VN: {
    GOLD: 0,
    SILVER: 20_000,
    STANDARD: 50_000,
  },
  OTHER: {
    GOLD: 80_000,
    SILVER: 100_000,
    STANDARD: 120_000,
  },
};

function calculateBaseShippingFee(
  tier: CustomerTier,
  country: Country
): number {
  return shippingRates[country][tier];
}

function calculateShippingFee(
  order: ShippingOrder,
  customer: ShippingCustomer,
  destination: ShippingDestination
): number {
  if (order.itemCount === 0) return 0;

  if (order.totalVnd >= 1_000_000 && customer.active) {
    return 0;
  }

  return calculateBaseShippingFee(
    customer.tier,
    destination.country
  );
}
~~~

**Điều được cải thiện:**

- Bảng giá thể hiện rõ mọi tổ hợp country x tier.
- Logic miễn phí chỉ xuất hiện một lần.
- Hàm chính có hai guard clause và một lời gọi có tên.
- Thêm một tier hoặc quốc gia làm lộ rõ chỗ phải cập nhật bảng và test.

**Điều cần bảo vệ:** miễn phí do đơn rỗng được kiểm tra trước; miễn phí do ngưỡng và trạng thái active vẫn có ưu tiên như trước; bảng giá giữ nguyên tất cả giá trị. Refactoring không được đổi quy tắc hoặc làm rơi một tổ hợp.

### 7.1. Bảng quyết định trước và sau

| Country | Tier | Phí cơ bản (VND) |
| --- | --- | ---: |
| VN | GOLD | 0 |
| VN | SILVER | 20.000 |
| VN | STANDARD | 50.000 |
| OTHER | GOLD | 80.000 |
| OTHER | SILVER | 100.000 |
| OTHER | STANDARD | 120.000 |

Điều kiện miễn phí:

| Điều kiện | Kết quả |
| --- | --- |
| itemCount === 0 | 0 VND |
| totalVnd >= 1.000.000 và active === true | 0 VND |
| Các trường hợp còn lại | Dùng phí trong bảng |

Bảng quyết định có thể làm code dễ kiểm tra hơn khi các biến thể là **dữ liệu**. Nếu mỗi tier có thuật toán, side effect hoặc dependency khác nhau, một bảng số đơn giản không còn đủ; khi đó cần policy/Strategy có contract.

## 8. Các loại coverage và chúng trả lời câu hỏi nào?

| Coverage | Kiểm tra | Không chứng minh |
| --- | --- | --- |
| **Statement coverage** | Câu lệnh có được chạy không? | Các đích true/false của quyết định |
| **Branch coverage** | Các nhánh/đích quyết định có được thực thi không? | Mọi tổ hợp điều kiện |
| **Condition coverage** | Mỗi điều kiện con từng nhận true và false chưa? | Mọi tổ hợp kết hợp của các điều kiện |
| **MC/DC** | Mỗi điều kiện Boolean có thể chứng minh ảnh hưởng độc lập đến kết quả quyết định chưa? | Toàn bộ mọi đường đi của chương trình |
| **Path coverage** | Các đường đi đã xác định có được thực thi không? | Mọi chuỗi lặp vô hạn hoặc toàn bộ miền đầu vào |

**100% branch coverage không đồng nghĩa 100% path coverage.** Với điều kiện ghép A && B, test có thể đi qua nhánh true và false nhưng chưa chứng minh riêng từng điều kiện độc lập ảnh hưởng kết quả. MC/DC được dùng trong một số lĩnh vực có yêu cầu assurance cao, nhưng không phải mục tiêu mặc định của mọi ứng dụng.

### 8.1. Branch coverage cho hàm tính phí

Một bộ test cần ít nhất các tình huống:

- Đơn rỗng.
- Đơn có hàng và country VN.
- Đơn có hàng và country OTHER.
- Mỗi tier trong mỗi country.
- Ngưỡng đơn vừa dưới, đúng bằng và trên 1.000.000 VND.
- Khách active và inactive khi tổng đơn đạt ngưỡng.

Không nhất thiết phải kiểm thử tích Descartes của mọi giá trị nếu một decision table hoặc phân tích tương đương chứng minh các nhóm đầu vào. Nhưng phải có test cho **mỗi quy tắc và ranh giới quan trọng**.

## 9. Test để bảo vệ nhánh và hành vi

~~~ts
import { describe, expect, it } from "vitest";

describe("calculateShippingFee", () => {
  it("miễn phí khi đơn không có hàng", () => {
    expect(calculateShippingFee(
      { itemCount: 0, totalVnd: 2_000_000 },
      { active: false, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(0);
  });

  it.each([
    ["VN", "GOLD", 0],
    ["VN", "SILVER", 20_000],
    ["VN", "STANDARD", 50_000],
    ["OTHER", "GOLD", 80_000],
    ["OTHER", "SILVER", 100_000],
    ["OTHER", "STANDARD", 120_000],
  ] as const)(
    "áp dụng bảng phí %s / %s",
    (country, tier, expected) => {
      expect(calculateShippingFee(
        { itemCount: 1, totalVnd: 100_000 },
        { active: false, tier },
        { country }
      )).toBe(expected);
    }
  );

  it("miễn phí khi đơn đạt ngưỡng và khách active", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 1_000_000 },
      { active: true, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(0);
  });

  it("không miễn phí khi chỉ đạt ngưỡng nhưng khách inactive", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 1_000_000 },
      { active: false, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(120_000);
  });

  it("không miễn phí khi khách active nhưng đơn dưới ngưỡng", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 999_999 },
      { active: true, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(120_000);
  });
});
~~~

Bộ test này kiểm tra bảng phí, guard clause và hai vế của điều kiện ghép. Nếu cần chứng minh riêng tác động của từng điều kiện, bổ sung case theo tiêu chí condition coverage/MC/DC. Các ví dụ là test minh họa; chưa được chạy trong repository của bài.

### 9.1. Đừng chỉ test để tăng phần trăm coverage

Test gọi một hàm với đầu vào bất kỳ nhưng không assert kết quả có thể tăng statement coverage mà không bảo vệ behavior. Test nên có:

- Tên thể hiện quy tắc.
- Input xác định.
- Kết quả hoặc lỗi mong đợi.
- Boundary value khi điều kiện có ngưỡng.
- Assertion về side effect nếu side effect thuộc contract.

## 10. Độ sâu lồng nhau và biểu thức Boolean

Một hàm có thể không quá dài nhưng vẫn khó đọc do nhiều điều kiện lồng nhau:

~~~ts
if (order !== null) {
  if (order.customer !== null) {
    if (order.customer.active) {
      if (order.totalVnd >= threshold && !order.isGift) {
        approve();
      }
    }
  }
}
~~~

Có thể diễn đạt điều kiện nghiệp vụ bằng tên:

~~~ts
function isEligibleForAutomaticApproval(order: Order): boolean {
  return order.customer !== null
    && order.customer.active
    && order.totalVnd >= threshold
    && !order.isGift;
}

if (order !== null && isEligibleForAutomaticApproval(order)) {
  approve();
}
~~~

Đoạn sau giảm nesting trong caller và đặt tên cho quyết định. Nhưng nếu isEligibleForAutomaticApproval chỉ chuyển toàn bộ biểu thức dài sang một hàm khác mà không có tên/contract dễ hiểu hơn, độ khó chỉ bị di chuyển. Hãy chọn tên thể hiện **ý nghĩa domain**, không phải tên chung như checkConditions.

### 10.1. Khi nào tách Boolean thành biến có tên?

~~~ts
const isLargeOrder = order.totalVnd >= 1_000_000;
const qualifiesForFreeShipping =
  isLargeOrder && customer.active;

if (qualifiesForFreeShipping) {
  return 0;
}
~~~

Biến có tên giúp người đọc hiểu điều kiện. Tuy nhiên, không nên tạo hàng chục biến condition1, isValid2, checkA; chúng không bổ sung semantics. Đặt tên cho **quyết định có ý nghĩa**, không đặt tên lại cú pháp.

## 11. Switch, polymorphism và decision table

Không phải mọi switch đều là smell. Một switch nhỏ, exhaustive trên enum có thể rất dễ đọc. Chỉ nên thay bằng Strategy hoặc polymorphism khi các nhánh đại diện cho **hành vi có thể thay thế**, có nhiều logic riêng hoặc thay đổi độc lập.

| Dạng quyết định | Cách biểu diễn có thể phù hợp |
| --- | --- |
| Các mức phí chỉ là số liệu theo cặp country/tier | Decision table hoặc map có kiểu |
| Mỗi phương thức giao hàng có thuật toán riêng | Strategy |
| Mỗi trạng thái có transition và hành vi riêng | State pattern hoặc state machine |
| Các điều kiện loại trừ đơn giản | Guard clause |
| Một số nhánh có chung xử lý nhưng khác input | Extract function |
| Quy tắc thuộc các bounded context khác nhau | Policy riêng và adapter, không ép thành một switch toàn cục |

Một abstraction mới có chi phí: interface, factory, wiring, test và kiến thức cần học. Chỉ dùng khi nó làm **trách nhiệm và lý do thay đổi rõ hơn**.

## 12. Dùng công cụ đo Cyclomatic/Cognitive Complexity

Các công cụ static analysis có thể báo chỉ số theo file, class hoặc function. Một số lựa chọn phổ biến:

| Công cụ | Có thể hỗ trợ | Lưu ý |
| --- | --- | --- |
| **ESLint complexity rule** | Báo Cyclomatic Complexity của function trong JavaScript/TypeScript | Cần cấu hình ngưỡng phù hợp; không đo đầy đủ cognitive difficulty |
| **SonarQube / SonarCloud** | Cyclomatic/Cognitive Complexity, issues, duplication và quality gate | Metric và rule phụ thuộc language analyzer/version |
| **Lizard** | Cyclomatic Complexity, số dòng và thông tin function trên nhiều ngôn ngữ | Kiểm tra parser hỗ trợ ngôn ngữ/phiên bản của dự án |
| **Code Climate hoặc nền tảng phân tích tương đương** | Báo maintainability và hotspot theo cấu hình | Cách tính, ngưỡng và khả năng tích hợp có thể khác |
| **Coverage tool** | Statement/branch/function coverage | Coverage không phải complexity; cần đọc cùng test report |

### 12.1. ESLint

Với dự án đã dùng ESLint, có thể bật rule complexity:

~~~js
// Ví dụ cấu hình ESLint:
export default [
  {
    rules: {
      complexity: ["warn", 10],
    },
  },
];
~~~

Ngưỡng **10** ở đây là ví dụ để bắt đầu thảo luận, không phải chuẩn áp dụng cho mọi function. Một số function điều phối hoặc parser có thể hợp lý khi vượt ngưỡng; một hàm thấp hơn ngưỡng vẫn có thể khó hiểu vì state, tên và side effect.

Có thể chạy lint bằng script đã có trong package:

~~~bash
npm run lint
~~~

Nếu dự án chưa có script đó, hãy xem cấu hình thực tế trước khi thêm lệnh mới. Không cài công cụ chỉ vì bài học đưa ví dụ.

### 12.2. SonarQube/SonarCloud

Sonar có thể hiển thị Cognitive Complexity cho function và file, cùng các rule về nesting hoặc code smell. Khi đọc report:

- Xem đúng function và đoạn code bị tính điểm.
- Mở issue để hiểu quy tắc nào làm điểm tăng.
- Kiểm tra liệu nhánh có phản ánh logic nghiệp vụ cần thiết không.
- Xem xu hướng theo thời gian, không chỉ số điểm ở một commit.
- Tránh hạ quality gate bằng cách chia function máy móc hoặc suppress rule mà không giải thích.

Tên rule và cách tính có thể thay đổi theo analyzer và phiên bản. Hãy dùng tài liệu của phiên bản dự án đang chạy để diễn giải số liệu.

### 12.3. Lizard

Lizard có thể chạy từ terminal nếu môi trường đã cài:

~~~bash
lizard src
~~~

Kết quả thường cung cấp danh sách function và các metric như CCN, số dòng, tham số tùy cấu hình/phiên bản. Dùng nó để tìm **hotspot cần đọc**, không dùng để tự động sửa hoặc từ chối code chỉ vì một số vượt ngưỡng.

## 13. Đọc metric đúng cấp độ

Một báo cáo có thể tổng hợp theo function, class, file hoặc toàn dự án. Cần biết **mẫu số và phạm vi** trước khi so sánh.

| Phạm vi | Câu hỏi | Cẩn trọng |
| --- | --- | --- |
| Function | Hàm nào có nhiều nhánh hoặc khó theo dõi? | Một hàm adapter phức tạp có thể không phải domain hotspot |
| Class | Một class chứa nhiều logic điều khiển không? | Tổng CC của class có thể là tổng nhiều method độc lập |
| File | File nào có nhiều function phức tạp? | File dài không đồng nghĩa một function khó |
| Module | Năng lực nào có nhiều hotspot? | Tổng hợp có thể che function rủi ro cao |
| Repository | Xu hướng phức tạp tăng hay giảm? | Số trung bình có thể che outlier |

**Không so sánh hai công cụ hoặc hai phiên bản như thể metric giống hệt nhau** nếu cách đếm khác. Khi thay tool/version, ghi nhận baseline mới và giải thích thay đổi phương pháp.

### 13.1. Trung bình có thể che khuất hotspot

Giả sử một module có 40 function, 39 function có CC = 2 và một function có CC = 35. Trung bình có thể trông không quá cao, nhưng function CC = 35 vẫn đáng xem xét. Ngược lại, một module có nhiều function CC = 8 không nhất thiết khó bảo trì nếu từng function nhỏ, có tên tốt và test rõ.

Hãy xem:

- Giá trị cao nhất và phân bố.
- Function thay đổi thường xuyên.
- Function có nhiều bug hoặc incident.
- Function có test yếu hoặc khó setup.
- Function nằm trên đường đi nghiệp vụ quan trọng.

## 14. Kết hợp complexity với coverage và change history

Metric chỉ hữu ích khi kết hợp với bằng chứng khác:

| Complexity | Branch coverage | Change/bug history | Hướng điều tra |
| --- | --- | --- | --- |
| Cao | Thấp | Thường xuyên thay đổi, có bug | Ưu tiên phân tích và test trước refactor |
| Cao | Cao | Ít thay đổi, behavior ổn định | Đọc xem complexity có phản ánh quy tắc thật; tránh refactor chỉ để giảm số |
| Thấp | Thấp | Có bug | Có thể thiếu test, phụ thuộc ẩn hoặc boundary chưa rõ |
| Thấp | Cao | Thường xuyên thay đổi | Xem coupling, naming, side effect và contract |
| Cao | Không có dữ liệu | Không rõ | Tạo baseline, bổ sung test và tìm owner trước khi kết luận |

Một **hotspot** thường đáng chú ý khi nhiều thay đổi tập trung vào cùng vùng code và vùng đó có độ phức tạp hoặc bug rate cao. Kết hợp lịch sử version control với metric giúp chọn nơi refactor có giá trị hơn việc chỉ sửa hàm có CC cao nhất.

### 14.1. Chỉ số hỗ trợ, không thay thế review

Đặt câu hỏi:

- Nhánh nào thường được sửa cùng một yêu cầu?
- Có hai nhánh thực hiện cùng một hành vi không?
- Có nhánh không thể đạt tới vì invariant?
- Điều kiện có phụ thuộc vào global state hoặc thời gian không?
- Tên method có phản ánh quyết định nghiệp vụ không?
- Có thể viết bảng quyết định mà stakeholder xác nhận được không?
- Một thay đổi có làm nhiều test không liên quan thất bại không?

## 15. Đặt ngưỡng và quality gate thế nào?

Không có một ngưỡng CC/Cognitive Complexity đúng cho mọi ngôn ngữ, dự án và loại function. Một ngưỡng chỉ có ý nghĩa khi biết:

1. Công cụ và phiên bản nào tính metric.
2. Đang đo function, class hay file.
3. Code hiện hữu có baseline ra sao.
4. Loại function nào có complexity tự nhiên cao, ví dụ parser, protocol handler hoặc state machine.
5. Team có năng lực và thời gian xử lý warning như thế nào.
6. Rule có được áp dụng cho code mới, code thay đổi hay toàn bộ legacy?

Một cách áp dụng có kiểm soát:

- Đo baseline toàn module.
- Đặt rule cho code mới hoặc function được chỉnh sửa.
- Ưu tiên hotspot có bug/change frequency cao.
- Cho phép exception có lý do và owner.
- Theo dõi xu hướng và điều chỉnh ngưỡng sau khi có dữ liệu.
- Không biến việc giảm điểm thành mục tiêu thưởng/phạt cá nhân.

Nếu team chỉ tối ưu điểm, code có thể bị chia thành nhiều hàm một dòng, tạo nhiều abstraction và khiến người đọc phải nhảy qua nhiều file hơn. **Metric tốt là metric dẫn đến câu hỏi tốt và quyết định tốt**, không phải con số thấp bằng mọi giá.

## 16. Refactor theo nguyên nhân, không theo điểm số

| Nguyên nhân quan sát được | Kỹ thuật có thể phù hợp | Kiểm tra sau thay đổi |
| --- | --- | --- |
| Nhiều nhánh lồng nhau chỉ để kiểm tra điều kiện đầu vào | Guard clauses | Thứ tự validation và lỗi có giữ nguyên? |
| Các nhánh là dữ liệu theo bảng | Decision table / lookup map | Có đủ tổ hợp và default rõ? |
| Một đoạn xử lý lặp trong nhiều nhánh | Extract Function | Hàm mới có tên và owner rõ? |
| Mỗi biến thể có thuật toán riêng | Strategy/Polymorphism | Contract có thay thế được không? |
| Switch xử lý state transition | State machine | Transition hợp lệ và không hợp lệ có được test? |
| Điều kiện Boolean khó đọc | Extract predicate / named variable | Tên có thể hiện nghiệp vụ? |
| Nhiều nhánh xử lý nhiều trách nhiệm | Extract Class/Move Method | Cohesion và dependency có tốt hơn? |
| Nhánh phụ thuộc global/time/random | Inject dependency hoặc truyền context | Test có deterministic và state có owner? |
| Nhiều điều kiện giống nhau ở nhiều module | Hợp nhất policy nếu cùng ngữ nghĩa | Không phá boundary hoặc gom hai policy khác nhau? |

### 16.1. Refactor theo từng bước

1. Viết characterization test cho behavior hiện tại.
2. Ghi lại quyết định và thứ tự ưu tiên của các nhánh.
3. Đổi một cấu trúc tại một thời điểm: guard clause, named predicate hoặc bảng dữ liệu.
4. Chạy test liên quan và xem diff để xác nhận behavior không đổi.
5. Đo lại metric bằng cùng công cụ/phiên bản.
6. Đọc lại hàm mới từ góc nhìn người chưa biết code.
7. Nếu metric giảm nhưng cần nhảy qua nhiều helper hoặc abstraction, cân nhắc điều chỉnh.

## 17. Các lỗi diễn giải metric thường gặp

**Coi CC là số test bắt buộc.** CC 10 không có nghĩa phải có đúng 10 test. Test cần dựa trên quy tắc, branch, boundary và rủi ro.

**Coi branch coverage 100% là đã test mọi tổ hợp.** Mỗi nhánh có thể chạy nhưng kết hợp điều kiện vẫn chưa được kiểm tra.

**Dùng CC để kết luận code dễ đọc.** CC không đo tên biến, domain language, hidden state, side effect hoặc kiến thức cần để hiểu.

**Dùng Cognitive Complexity như chân lý khách quan.** Đây là heuristic theo quy tắc công cụ; hai người có thể thấy độ khó khác nhau, và analyzer có thể đổi cách tính.

**Chia function chỉ để qua ngưỡng.** Nếu helper không có tên nghĩa, không tạo boundary và làm người đọc phải nhảy liên tục, độ khó chỉ chuyển vị trí.

**Xóa nhánh vì khó test.** Một nhánh có thể bảo vệ invariant hoặc yêu cầu pháp lý. Hãy xác minh nghiệp vụ trước khi bỏ.

**Thay switch bằng Strategy không cần thiết.** Một bảng dữ liệu hoặc switch exhaustive nhỏ có thể dễ đọc hơn hệ class.

**Bỏ qua exception và early return.** Các lối thoát, finally và side effect có thể là phần quan trọng của control flow.

**So sánh số đo từ công cụ khác nhau.** Phải biết cách tính và phạm vi trước khi kết luận metric tăng/giảm.

**Dùng ngưỡng như KPI cá nhân.** Điều đó khuyến khích tối ưu con số thay vì giảm rủi ro và cải thiện khả năng bảo trì.

## 18. Tình huống luyện tập

### Tình huống A — CC cao nhưng rule rõ

Một parser xử lý 12 token loại trừ nhau bằng switch, mỗi case ngắn, exhaustive và có test cho mọi token. CC cao hơn ngưỡng nội bộ.

**Câu hỏi:** Có cần tách thành 12 class Strategy?

**Gợi ý:** Chưa chắc. Switch có thể phản ánh đúng grammar. Xem cognitive difficulty, tần suất thay đổi và khả năng thêm token; giữ cấu trúc đơn giản nếu nó dễ đọc và test.

### Tình huống B — CC thấp nhưng khó hiểu

Một function có CC = 2 nhưng đọc tenant từ AsyncLocalStorage, thay đổi singleton và phát event.

**Câu hỏi:** Metric nào chưa phản ánh rủi ro?

**Gợi ý:** CC đo nhánh, không đo hidden dependency/shared state. Kiểm tra ownership, side effect, test isolation và dependency boundary.

### Tình huống C — Branch coverage cao nhưng tổ hợp thiếu

Điều kiện isPremium && isActive có branch coverage 100%, nhưng test chỉ kiểm tra cả hai true và cả hai false.

**Câu hỏi:** Còn trường hợp nào cần xem?

**Gợi ý:** Hai tổ hợp một true, một false. Nếu assurance cần chứng minh từng điều kiện ảnh hưởng độc lập, xem condition coverage hoặc MC/DC.

### Tình huống D — Nhiều nhánh chỉ khác dữ liệu

Hàm tính phí có 20 nhánh theo quốc gia và hạng khách hàng; mỗi nhánh chỉ trả một số tiền.

**Câu hỏi:** Kỹ thuật nào nên thử trước?

**Gợi ý:** Decision table/lookup map có kiểu, sau đó test toàn bộ tổ hợp hợp lệ. Nếu mỗi tổ hợp có thuật toán riêng, xem policy/Strategy.

### Tình huống E — Guard clause làm đổi behavior

Một hàm cũ kiểm tra quyền trước khi kiểm tra dữ liệu. Sau refactor, guard clause kiểm tra dữ liệu trước và trả lỗi khác.

**Câu hỏi:** Vì sao số nhánh giảm chưa đủ?

**Gợi ý:** Thứ tự validation và lỗi là behavior quan sát được. Viết test cho input có nhiều điều kiện sai và giữ ưu tiên theo contract.

### Tình huống F — NPath tăng nhanh

Một hàm có 8 điều kiện Boolean độc lập nối tiếp nhau. Nhóm cho rằng chỉ cần test mỗi điều kiện một lần.

**Câu hỏi:** Rủi ro là gì?

**Gợi ý:** Có thể có tới 256 tổ hợp Boolean trước khi xét ràng buộc. Không nhất thiết test hết nếu có equivalence class và invariant, nhưng phải phân tích tương tác quan trọng và các điều kiện kết hợp.

### Tình huống G — Metric giảm nhưng code khó đọc hơn

Nhóm tách một hàm thành 14 helper chỉ có một dòng, tên như checkA, checkB, doStep3; Cognitive Complexity giảm.

**Câu hỏi:** Có nên giữ refactor?

**Gợi ý:** Đọc luồng từ caller, xem helper có tên nghiệp vụ và cohesion không. Có thể gộp lại hoặc đặt tên rõ; metric giảm không bù được chi phí nhảy ngữ cảnh.

### Tình huống H — Một nhánh không thể đạt tới

Static analyzer báo nhánh quantity < 0 không được chạy; domain invariant và schema đã bảo đảm quantity không âm.

**Câu hỏi:** Có nên xóa kiểm tra?

**Gợi ý:** Xác định ranh giới tin cậy. Nếu dữ liệu có thể đến từ nguồn không được validate, check vẫn có thể là defense-in-depth. Nếu invariant được bảo vệ tại boundary và check chỉ lặp lại vô ích, có thể loại sau khi ghi rõ contract.

## 19. Checklist đánh giá độ phức tạp nhánh và luồng điều khiển

1. **Phạm vi:** Metric đang đo function, class, file hay module? Công cụ và phiên bản nào?
2. **Cyclomatic:** Có bao nhiêu điểm quyết định và đường đi độc lập theo quy ước công cụ?
3. **Cognitive:** Nesting, Boolean expression và chuyển luồng có buộc người đọc giữ nhiều ngữ cảnh không?
4. **NPath:** Các nhánh nối tiếp có làm số tổ hợp tăng nhanh? Có invariant loại trừ tổ hợp nào?
5. **Branch coverage:** Mỗi đích true/false quan trọng đã được test chưa?
6. **Condition/MC/DC:** Điều kiện ghép có cần chứng minh tác động độc lập không?
7. **Business context:** Nhánh phản ánh rule thật hay cấu trúc code lặp/khó hiểu?
8. **Priority:** Early return, exception và thứ tự validation có phải behavior được cam kết?
9. **Ownership:** Các nhánh có cùng lý do thay đổi và cùng owner không?
10. **Refactoring:** Guard clause, decision table, Extract Function, Strategy hay giữ nguyên là phù hợp?
11. **Regression:** Có characterization và test cho boundary value, tổ hợp quan trọng, side effect?
12. **Trade-off:** Metric giảm có thực sự làm code dễ đọc, test và thay đổi hơn?
13. **Trend:** Hotspot có thay đổi thường xuyên hoặc gây bug? Có thể ưu tiên nó hơn function chỉ có điểm cao?
14. **Quality gate:** Ngưỡng có baseline, exception và cách xử lý rõ hay đang trở thành KPI máy móc?

## Ghi nhớ

- **Cyclomatic Complexity** ước lượng số đường đi độc lập theo đồ thị điều khiển; **Cognitive Complexity** tập trung vào nỗ lực theo dõi luồng; **NPath** phản ánh số tổ hợp đường đi theo mô hình tính của công cụ.
- **Branch coverage không phải path coverage** và không chứng minh mọi tổ hợp điều kiện đã được kiểm tra.
- **Nesting, điều kiện ghép, thứ tự ưu tiên và side effect** có thể làm code khó hiểu ngay cả khi CC không cao.
- **Dùng static analysis để tìm hotspot**, sau đó đọc code, xác minh quy tắc nghiệp vụ, lịch sử thay đổi và test trước khi refactor.
- **Chọn refactoring theo nguyên nhân**: guard clause, decision table, named predicate, Extract Function hoặc Strategy khi phù hợp; đừng tối ưu điểm số bằng cách chia nhỏ máy móc.
