# Nhận diện vòng lặp (Loops) che khuất ý định của phép xử lý

Một đoạn chương trình duyệt các dòng hàng trong đơn. Chỉ trong một vòng **for**, nó kiểm tra dữ liệu, bỏ qua hàng không được chọn, cộng tiền, đếm sản phẩm vật lý, thu thập mã SKU và ném lỗi khi tổng vượt giới hạn. Kết quả có thể đúng, nhưng người sửa phải đọc từng lệnh và lần theo các biến mới hiểu **vòng lặp đang thực hiện những quyết định gì**. Khi thêm một yêu cầu nhỏ, ví dụ “không tính hàng chưa chọn vào tổng tiền”, rất dễ đặt điều kiện ở sai chỗ và vô tình đổi một phép xử lý khác.

Đây là tình huống gợi ý **Confusing Loops (vòng lặp khó hiểu)**. Vấn đề không phải sự tồn tại của từ khóa **for**, **while** hay **forEach**; đó là khi **ý định của phép xử lý bị che bởi cách điều khiển vòng lặp, nhiều biến trạng thái, nhánh rẽ, tác dụng phụ hoặc những bước không liên quan bị trộn lẫn**.

Bài học thuộc chương **Vòng lặp khó hiểu** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, nơi người học luyện nhận diện Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery và các dấu hiệu thiết kế khác bằng **ngữ cảnh, test, chỉ số và lịch sử thay đổi**. Trọng tâm ở đây là đọc ra ý định của một vòng lặp, xác minh hành vi trước khi sửa, rồi chọn giữa **đặt tên, Extract Function, tách các pha, dùng map/filter/reduce, dùng vòng lặp rõ ràng hoặc không thay đổi gì**. Mục tiêu không phải tối đa hóa số hàm hay xóa sạch mọi vòng lặp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các dấu hiệu vòng lặp khó hiểu: nhiều trách nhiệm, điều kiện lồng nhau, biến đếm khó theo dõi, trạng thái tạm, **break/continue** không rõ và tác dụng phụ.
2. Diễn đạt vòng lặp thành các **phép xử lý có tên**: kiểm tra, lọc, biến đổi, tổng hợp, tìm phần tử, kiểm tra điều kiện hoặc ghi kết quả.
3. Phân biệt trường hợp nên dùng **for...of**, **filter**, **map**, **reduce**, **find**, **some**, **every** và thao tác gom nhóm.
4. Refactor một đoạn TypeScript mà vẫn bảo toàn **tập dữ liệu, thứ tự, điều kiện lỗi, tính lặp, đơn vị tiền và mức độ phức tạp chấp nhận được**.
5. Phát hiện lỗi thường đi kèm: **off-by-one**, sửa mảng trong khi duyệt, vòng lặp lồng nhau tốn kém và **forEach(async ...)** không chờ Promise.
6. Thiết kế test và cách đo để đánh giá khả năng đọc hiểu, lỗi hồi quy và chi phí thay đổi, thay vì đánh giá chỉ bằng số dòng.

## 2. Vòng lặp là cấu trúc điều khiển, không phải một code smell tự thân

**Vòng lặp** diễn tả cách lặp: bắt đầu ở đâu, tiếp tục khi nào, thay đổi biến điều khiển thế nào, dừng ở đâu. Nhưng **nghiệp vụ thường quan tâm điều được tính**: các dòng được chọn, tổng tiền, SKU có thể giao, phần tử đầu tiên thỏa điều kiện hoặc việc mọi dòng đã hợp lệ hay chưa.

Một vòng lặp dễ hiểu khi **ý định và dữ liệu đầu ra** có thể nhận ra tương đối nhanh, các biến được đặt tên rõ, bất biến được giữ và các thao tác có chung lý do thay đổi. Ngược lại, nếu muốn biết nó đang làm gì phải mô phỏng từng lần tăng **i**, từng nhánh **continue** và mỗi biến tích lũy, có thể đang có cơ hội cải thiện.

### 2.1. Một vòng for ngắn, rõ ràng là hoàn toàn hợp lý

~~~ts
function sumQuantities(quantities: readonly number[]): number {
  let total = 0;
  for (const quantity of quantities) {
    total += quantity;
  }
  return total;
}
~~~

Đây là phép **tổng hợp** có tên phù hợp. Nó chưa kiểm tra giới hạn số nguyên hoặc dữ liệu đầu vào, nên chỉ là ví dụ cấu trúc. Không có lý do mặc định để thay bằng **reduce** nếu nhóm thấy vòng lặp trên dễ đọc hơn. Các quy tắc nghiệp vụ và kiểm tra số học cần được bổ sung khi được dùng trong môi trường thật.

### 2.2. Dấu hiệu đáng điều tra

| Dấu hiệu | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Nhiều nhiệm vụ trong một vòng | Vừa kiểm tra, tính giá, ghi log, gửi email | Có thể tách quyết định thuần khỏi tác dụng phụ không? |
| Điều kiện lồng nhiều tầng | Nhiều **if/else**, **continue**, **break** | Mỗi nhánh đang phục vụ điều kiện nghiệp vụ nào? |
| Nhiều biến tích lũy | **total**, **count**, **found**, **previous**, **result** | Các giá trị có thuộc cùng một phép tổng hợp không? |
| Dùng chỉ số dù không cần | **arr[i]**, **arr[i + 1]** lặp đi lặp lại | Có thể duyệt phần tử trực tiếp bằng **for...of** không? |
| Sửa collection đang duyệt | **splice()** rồi tăng **i** | Có thể bỏ sót phần tử hoặc làm sai thứ tự không? |
| Vòng lặp lồng nhau | Tìm từng SKU trong toàn bộ danh mục | Có cần index/map nếu dữ liệu lớn không? |
| Kết hợp I/O với xử lý dữ liệu | **await** trong vòng, ghi DB theo từng dòng | Thứ tự, transaction, số request và mức song song có chủ đích không? |
| Đặt tên theo thao tác máy | **processLoop**, **doItems** | Có thể đặt tên theo kết quả/nghiệp vụ không? |

Một vòng lặp có nhiều biến **không tự động sai**: thuật toán streaming có thể cần tính nhiều thống kê trong **một lượt duyệt** để tiết kiệm bộ nhớ. Hãy xem độ phức tạp của dữ liệu, yêu cầu hiệu năng và điều kiện bảo toàn hành vi.

## 3. Đọc ý định trước khi đọc cú pháp

Khi gặp một vòng lặp khó hiểu, hãy diễn đạt nó bằng câu:

**“Với tập dữ liệu X, chọn/kiểm tra/biến đổi/tổng hợp Y theo quy tắc Z, rồi trả kết quả W.”**

Ví dụ, thay vì “lặp từ i = 0 đến n, kiểm tra selected, cộng a và đẩy b”, hãy thử mô tả: **“Tính tổng tiền của các dòng đã chọn và lập danh sách SKU vật lý cần giao, giữ thứ tự xuất hiện.”** Câu này chỉ ra cả kết quả và các điều kiện có thể cần bảo vệ.

### 3.1. Những ý định phổ biến

| Ý định | Công cụ hoặc cách thể hiện | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Lọc** phần tử | **filter**, vòng lặp có điều kiện | Điều kiện được áp trước hay sau validation? |
| **Biến đổi từng phần tử** | **map**, vòng lặp tạo kết quả mới | Có giữ thứ tự và số phần tử không? |
| **Tổng hợp một kết quả** | **reduce**, một vòng lặp với accumulator | Có đúng giá trị khởi đầu và luật kết hợp không? |
| **Tìm phần tử đầu** | **find**, vòng lặp có **break** | “Đầu tiên” theo thứ tự nào, có side effect không? |
| **Có ít nhất một phần tử** | **some** | Có được dừng sớm không? |
| **Mọi phần tử đều thỏa** | **every** | Tập rỗng được xem là hợp lệ chứ? |
| **Gom nhóm** | **Map**, dictionary hoặc thuật toán nhóm | Khóa có duy nhất, thứ tự có quan trọng không? |
| **Xử lý tuần tự có I/O** | **for...of** + **await** | Có bắt buộc chờ bước trước không? |
| **Một lượt duyệt nhiều thống kê** | **for...of** với tên rõ hoặc reducer gọn | Tách thành nhiều lượt có làm tăng chi phí không? |

Một kỹ thuật không tự tạo ra ý định: **reduce** chứa nhiều nhánh và sửa nhiều đối tượng phụ đôi khi khó hiểu hơn vòng **for** ban đầu. Tên và hợp đồng của phép xử lý quan trọng hơn việc dùng cú pháp “functional”.

### 3.2. Phân biệt kết quả, điều kiện lọc và tác dụng phụ

Một vòng lặp có thể vừa **tính tổng** vừa **gửi thông báo**. Hai việc này khác nhau về khả năng retry, kiểm thử và thất bại. Có thể tách một hàm tính toán thuần để tạo danh sách quyết định, sau đó một use case thực hiện tác dụng phụ. Nhưng nếu ứng dụng cần transaction hay xử lý streaming, ranh giới phải được chọn theo yêu cầu, không áp dụng quy tắc “mỗi bước một hàm” một cách cơ học.

## 4. Tình huống xuyên suốt: tổng hợp các dòng trong đơn hàng

Giả sử giao diện checkout gửi nhiều dòng hàng. Hệ thống cần:

- Kiểm tra **mọi dòng**, kể cả dòng không được chọn, vì chúng thuộc payload đầu vào phải hợp lệ.
- Chỉ tính tổng tiền **những dòng có selected = true**.
- Đếm số đơn vị hàng **physical** được chọn để xử lý giao hàng.
- Thu thập mã **SKU vật lý được chọn theo thứ tự xuất hiện**, **không tự gộp các SKU trùng nhau**.
- Không thay đổi mảng đầu vào hoặc dòng hàng.
- Dùng **số nguyên xu** để tránh phép tính tiền từ số thực, đồng thời phát hiện tổng không nằm trong phạm vi **Number.MAX_SAFE_INTEGER**.

Đây là **hợp đồng minh họa** của bài học, chưa tính thuế, phí vận chuyển, chiết khấu hoặc tồn kho. Trong sản phẩm thật, tổng tiền còn phải được tính từ **giá đáng tin cậy ở server**, không dùng giá do client tự khai làm nguồn sự thật.

### 4.1. Các kiểu dữ liệu

~~~ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
  kind: "physical" | "digital";
  selected: boolean;
}>;

type OrderSummary = Readonly<{
  subtotalCents: number;
  physicalUnits: number;
  physicalSkus: readonly string[];
}>;
~~~

Đối với ví dụ, SKU có từ 1 đến 20 ký tự in hoa, số hoặc dấu gạch ngang. Số lượng từ **1 đến 10.000**; giá mỗi đơn vị từ **0 đến 1.000.000.000 xu**. Những giới hạn này chỉ để cho bài dễ kiểm tra, **không phải chính sách mặc định của mọi nền tảng thương mại điện tử**. Tổng có thể vượt giới hạn số nguyên an toàn nếu có quá nhiều dòng, nên vẫn cần kiểm tra khi cộng.

## 5. Phiên bản vòng lặp khó đọc: nhiều quyết định chen nhau

~~~ts
function summarizeOrderLinesLegacy(
  lines: readonly OrderLine[]
): OrderSummary {
  let subtotalCents = 0;
  let physicalUnits = 0;
  const physicalSkus: string[] = [];

  for (let i = 0; i < lines.length; i++) {
    const x = lines[i];
    if (
      typeof x.sku !== "string" ||
      !/^[A-Z0-9-]{1,20}$/.test(x.sku) ||
      !Number.isSafeInteger(x.quantity) ||
      x.quantity < 1 ||
      x.quantity > 10_000 ||
      !Number.isSafeInteger(x.unitPriceCents) ||
      x.unitPriceCents < 0 ||
      x.unitPriceCents > 1_000_000_000 ||
      (x.kind !== "physical" && x.kind !== "digital") ||
      typeof x.selected !== "boolean"
    ) {
      throw new Error("INVALID_ORDER_LINE");
    }

    if (!x.selected) continue;
    const value = x.quantity * x.unitPriceCents;
    if (subtotalCents > Number.MAX_SAFE_INTEGER - value) {
      throw new Error("ORDER_TOTAL_OVERFLOW");
    }
    subtotalCents += value;

    if (x.kind === "physical") {
      physicalSkus.push(x.sku);
      if (
        physicalUnits > Number.MAX_SAFE_INTEGER - x.quantity
      ) {
        throw new Error("ORDER_QUANTITY_OVERFLOW");
      }
      physicalUnits += x.quantity;
    }
  }

  return { subtotalCents, physicalUnits, physicalSkus };
}
~~~

Với giả định ở trên, mã có thể cho kết quả đúng. Nhưng vòng lặp đang gánh **ít nhất bốn trách nhiệm đọc hiểu**: kiểm tra cấu trúc, quyết định chọn dòng, cộng tiền và thu thập hàng vật lý. Điều kiện dài khiến mục tiêu bị đẩy xuống cuối; biến **x** và **value** chưa giải thích ý nghĩa rõ như **line** hoặc **lineTotalCents**.

Đây là **smell về mức độ rõ ý định**, chưa phải bằng chứng phải bỏ vòng for. Nếu chỉ thay toàn bộ bằng một câu **reduce** với cùng số nhánh, có thể còn khó hơn. Bước đầu là diễn đạt những hợp đồng đang được bảo vệ và kiểm tra tác động khi thay đổi.

### 5.1. Những điều không được vô tình đổi

1. **Dòng chưa chọn vẫn bị validation.** Đưa **filter(selected)** lên trước validation sẽ làm dữ liệu sai ở dòng chưa chọn không bị phát hiện.
2. **Các SKU vật lý trùng nhau được giữ nguyên.** Thay mảng bằng **Set** sẽ làm mất lần xuất hiện lặp; đây là thay đổi hành vi.
3. **Thứ tự SKU giống thứ tự dòng đầu vào.** Dùng **sort** hoặc gom nhóm có thể đổi thứ tự.
4. **Dòng digital vẫn được tính vào subtotal** nếu được chọn, nhưng không cộng vào physicalUnits.
5. **Các dòng không được sửa.** Đặt field **selected = false** hoặc **quantity = ...** trong phép tổng hợp sẽ tạo tác dụng phụ không thuộc hợp đồng.
6. **Lỗi số học vẫn được bảo vệ.** Không được bỏ kiểm tra overflow chỉ vì đổi vòng lặp sang hàm chuỗi.

### 5.2. Hai cách hiểu về dữ liệu “chưa chọn”

Một sản phẩm khác có thể muốn **bỏ qua hoàn toàn dòng chưa chọn, kể cả validation**. Đó là hợp đồng khác, cũng có thể hợp lý. Trong bài này ta chủ ý **validate tất cả** để minh họa thứ tự của các bước. Trước refactoring, cần xác định yêu cầu thực bằng test và thảo luận nghiệp vụ; không tự áp một quan điểm chung cho mọi checkout.

## 6. Viết test đặc trưng trước khi đổi cấu trúc

Ta tạo dữ liệu có cả dòng vật lý, dòng digital, SKU lặp và dòng không được chọn:

~~~ts
import assert from "node:assert/strict";

const exampleLines: readonly OrderLine[] = [
  {
    sku: "BOOK-A",
    quantity: 2,
    unitPriceCents: 1_500,
    kind: "physical",
    selected: true
  },
  {
    sku: "EBOOK",
    quantity: 1,
    unitPriceCents: 990,
    kind: "digital",
    selected: true
  },
  {
    sku: "BOOK-A",
    quantity: 1,
    unitPriceCents: 1_500,
    kind: "physical",
    selected: true
  },
  {
    sku: "OTHER",
    quantity: 3,
    unitPriceCents: 500,
    kind: "physical",
    selected: false
  }
];

assert.deepEqual(summarizeOrderLinesLegacy(exampleLines), {
  subtotalCents: 5_490,
  physicalUnits: 3,
  physicalSkus: ["BOOK-A", "BOOK-A"]
});

assert.deepEqual(summarizeOrderLinesLegacy([]), {
  subtotalCents: 0,
  physicalUnits: 0,
  physicalSkus: []
});
~~~

Tổng **5.490 xu** bằng 3.000 + 990 + 1.500; dòng **OTHER** không được tính. PhysicalUnits = 2 + 1 = 3; **BOOK-A xuất hiện hai lần** trong physicalSkus vì đó là hợp đồng đã chọn. Test giúp người sửa biết “kết quả đúng” là gì trước khi chỉnh vòng lặp.

### 6.1. Test những điều kiện dễ bị thay đổi vô tình

~~~ts
const invalidUnselected: readonly OrderLine[] = [{
  sku: "BAD",
  quantity: 0,
  unitPriceCents: 100,
  kind: "physical",
  selected: false
}];

assert.throws(
  () => summarizeOrderLinesLegacy(invalidUnselected),
  /INVALID_ORDER_LINE/
);

const tooLarge: readonly OrderLine[] = Array.from(
  { length: 901 },
  () => ({
    sku: "BIG",
    quantity: 10_000,
    unitPriceCents: 1_000_000_000,
    kind: "digital" as const,
    selected: true
  })
);

assert.throws(
  () => summarizeOrderLinesLegacy(tooLarge),
  /ORDER_TOTAL_OVERFLOW/
);
~~~

**901 × 10.000 × 1.000.000.000 = 9,01 × 10^15** xu, vượt **Number.MAX_SAFE_INTEGER = 9.007.199.254.740.991**. Test này kiểm tra tổng tích lũy, không phải mức giá thực tế hợp lý của một cửa hàng. Các test quan trọng khác gồm SKU sai hình dạng, kiểu kind không hợp lệ khi dữ liệu đến từ JSON, và việc mảng đầu vào không bị sửa.

### 6.2. Characterization test không nên khóa một bug làm hành vi bắt buộc

Nếu vòng lặp cũ vô tình bỏ dòng đầu, hoặc tính trùng tiền, một **characterization test** có thể ghi lại lỗi để tìm nguyên nhân. Nhưng khi đã xác nhận đó là bug, test hồi quy cuối nên phản ánh **hành vi được yêu cầu**, chứ không tiếp tục buộc chương trình cho kết quả sai. Hãy tách rõ **refactoring giữ hành vi được chấp nhận** và **sửa bug/thay đổi nghiệp vụ** trong PR hoặc các commit.

## 7. Refactor tối thiểu: đặt tên ý định, giữ một lượt duyệt

Khi tổng hợp nhiều giá trị trong **một lượt** và yêu cầu giữ thứ tự, **for...of** có thể rất rõ ràng. Trước tiên trích kiểm tra đầu vào thành một hàm có tên:

~~~ts
function assertValidOrderLine(line: OrderLine): void {
  if (
    typeof line.sku !== "string" ||
    !/^[A-Z0-9-]{1,20}$/.test(line.sku) ||
    !Number.isSafeInteger(line.quantity) ||
    line.quantity < 1 ||
    line.quantity > 10_000 ||
    !Number.isSafeInteger(line.unitPriceCents) ||
    line.unitPriceCents < 0 ||
    line.unitPriceCents > 1_000_000_000 ||
    (line.kind !== "physical" && line.kind !== "digital") ||
    typeof line.selected !== "boolean"
  ) {
    throw new Error("INVALID_ORDER_LINE");
  }
}
~~~

Trong một hệ thống thật, dữ liệu **raw** ở HTTP phải được parse từ **unknown** trước khi ép thành **OrderLine**. Hàm này minh họa kiểm tra runtime cho các field theo hợp đồng. Việc tách không loại bỏ validation, mà làm rõ đó là **một bước có trách nhiệm riêng**.

Phiên bản đọc dễ hơn nhưng **vẫn dùng vòng lặp một lượt**:

~~~ts
function summarizeOrderLines(
  lines: readonly OrderLine[]
): OrderSummary {
  let subtotalCents = 0;
  let physicalUnits = 0;
  const physicalSkus: string[] = [];

  for (const line of lines) {
    assertValidOrderLine(line);
    if (!line.selected) continue;

    const lineTotalCents = line.quantity * line.unitPriceCents;
    if (subtotalCents > Number.MAX_SAFE_INTEGER - lineTotalCents) {
      throw new Error("ORDER_TOTAL_OVERFLOW");
    }
    subtotalCents += lineTotalCents;

    if (line.kind === "physical") {
      if (
        physicalUnits > Number.MAX_SAFE_INTEGER - line.quantity
      ) {
        throw new Error("ORDER_QUANTITY_OVERFLOW");
      }
      physicalUnits += line.quantity;
      physicalSkus.push(line.sku);
    }
  }

  return { subtotalCents, physicalUnits, physicalSkus };
}
~~~

Trong phiên bản này, **ý định từng bước dễ nhìn hơn**: kiểm tra một dòng, bỏ qua dòng không chọn, cộng tiền, rồi xử lý riêng hàng vật lý. Ta không bắt người đọc theo chỉ số **i** khi không cần. **Continue** vẫn được dùng vì ở đây nó diễn đạt **guard clause** rõ: dòng không chọn không đóng góp vào kết quả.

Đây là **hai phiên bản thay thế** của cùng logic, không phải code để ghép cả hai vào một file rồi gọi cả hai trong sản phẩm. Có thể dùng một test suite chung để so sánh hành vi.

### 7.1. Vì sao chưa tách mọi câu lệnh thành helper?

Nếu tạo **addMoney()**, **increaseQuantity()**, **appendSku()** và **handleSelectedLine()** chỉ để che mỗi phép cộng hoặc push, người đọc lại phải nhảy file. **Extract Function** có ích khi phần được trích có **một ý nghĩa và hợp đồng tự đứng được**, chứ không phải mục tiêu giảm độ dài từng khối bằng mọi giá.

### 7.2. Vòng lặp đơn không phải lúc nào cũng tối ưu

Nếu nghiệp vụ thêm nhiều loại thống kê phức tạp hoặc quy tắc không liên quan, việc gộp chúng vào một vòng có thể thành **Long Method**. Khi đó cân nhắc tách **pha xác thực**, **pha chọn dòng**, **pha tổng hợp** hoặc thành phần chuyên biệt. Nhưng nếu đầu vào rất lớn hoặc chạy theo stream, nhiều lượt duyệt và mảng tạm có thể là chi phí đáng kể. Quyết định cần dựa vào kích thước dữ liệu và profile thật.

## 8. Khi ý định có thể diễn đạt bằng filter, map, reduce

Các toán tử collection giúp người đọc thấy **quan hệ giữa đầu vào và đầu ra**. Tuy nhiên, không nên dùng một chuỗi thao tác chỉ vì trông hiện đại hơn:

~~~ts
// Giả sử mỗi dòng đã được kiểm tra theo cùng hợp đồng.
function selectedPhysicalSkus(
  lines: readonly OrderLine[]
): string[] {
  return lines
    .filter(line => line.selected && line.kind === "physical")
    .map(line => line.sku);
}
~~~

Hai phép có mục đích khác nhau: **filter** chọn các dòng được chọn và là hàng vật lý, **map** chỉ lấy SKU. Với các mảng JavaScript thông thường, cả hai bảo toàn thứ tự các phần tử được giữ lại; SKU trùng vẫn xuất hiện nhiều lần. Hàm này rõ ý định nếu chỉ cần **một danh sách SKU**.

### 8.1. Dùng reduce cho tổng hợp một kết quả đơn giản

~~~ts
function selectedQuantityTotal(
  lines: readonly OrderLine[]
): number {
  return lines.reduce((total, line) => {
    return line.selected ? total + line.quantity : total;
  }, 0);
}
~~~

Ví dụ này chỉ trình bày ý định cộng số lượng, **chưa thay thế validation và kiểm tra overflow** của use case chính. Nếu muốn đưa vào code thực, phải giữ các bất biến tương ứng.

**Reduce** có thể dễ hiểu khi accumulator là **một kết quả** và callback có logic đơn giản. Với một object accumulator chứa năm mảng, bốn counter, vài cờ và nhánh rẽ lồng nhau, reducer có thể **khó đọc hơn** một vòng **for...of**. Thêm kiểu dữ liệu hoặc tạo nhiều callback nhỏ cũng không tự làm rõ mục đích.

### 8.2. Thứ tự các bước ảnh hưởng hành vi

Giả sử use case yêu cầu **validate toàn bộ các dòng**, kể cả dòng chưa chọn. Chuỗi sau **thay đổi hợp đồng**:

~~~ts
// KHÔNG tương đương với yêu cầu ở phần 4:
const onlySelected = exampleLines.filter(line => line.selected);
onlySelected.forEach(assertValidOrderLine);
~~~

Dòng sai nhưng **selected = false** sẽ không được kiểm tra. Cách giữ hợp đồng khi muốn nhiều pha:

~~~ts
for (const line of exampleLines) {
  assertValidOrderLine(line);
}
const selected = exampleLines.filter(line => line.selected);
~~~

Cách này thêm một lượt duyệt, nhưng **rõ hai pha độc lập**. Nếu dữ liệu có kích thước nhỏ hoặc trung bình và không nằm trên đường xử lý nóng, lợi ích đọc hiểu có thể đáng chi phí. Với stream không tua lại hoặc collection rất lớn, cân nhắc giữ vòng một lượt với guard rõ ràng.

### 8.3. Map không phải nơi tốt để thực hiện side effect

~~~ts
// Khó đọc: dùng map chỉ để thay đổi biến bên ngoài.
let accumulatedCents = 0;
exampleLines.map(line => {
  if (line.selected) {
    accumulatedCents += line.unitPriceCents * line.quantity;
  }
  return null;
});
~~~

Ở đây kết quả mảng của **map** không được sử dụng; chỉ có side effect. Nếu chủ ý thực hiện hành động cho từng phần tử, **for...of** hoặc **forEach** đồng bộ có thể thể hiện tốt hơn. Nếu muốn **tạo mảng mới**, dùng **map** trả giá trị mới. Trường hợp tiền ở đây còn cần validation và overflow như phần trước.

## 9. Khi nào dùng find, some, every thay vì tự quản cờ?

Một vòng lặp thường xuất hiện chỉ để tìm phần tử đầu hoặc kiểm tra điều kiện:

~~~ts
function hasSelectedPhysicalItem(lines: readonly OrderLine[]): boolean {
  return lines.some(
    line => line.selected && line.kind === "physical"
  );
}

function firstSelectedDigitalLine(
  lines: readonly OrderLine[]
): OrderLine | undefined {
  return lines.find(
    line => line.selected && line.kind === "digital"
  );
}

function allSelectedLinesHavePositiveQuantity(
  lines: readonly OrderLine[]
): boolean {
  return lines
    .filter(line => line.selected)
    .every(line => line.quantity > 0);
}
~~~

Các hàm trên **không thực hiện validation toàn bộ payload** như use case chính; chúng minh họa các câu hỏi riêng. **some** trả về true khi có ít nhất một phần tử; **find** trả phần tử đầu theo thứ tự duyệt; **every** chỉ trả true khi tất cả phần tử được kiểm tra thỏa điều kiện.

### 9.1. Điều kiện dừng sớm có thể quan trọng

**some**, **every** và **find** thường **dừng ngay khi có đủ thông tin**. Nếu predicate chỉ kiểm tra dữ liệu, đây là lợi ích. Nhưng nếu predicate còn ghi log, cập nhật counter hoặc kiểm tra tất cả phần tử để phát hiện lỗi, thay từ vòng lặp duyệt hết sang **some** có thể làm mất các side effect và lỗi của phần tử phía sau.

### 9.2. Tập rỗng có ngữ nghĩa riêng

Trong JavaScript, **[].some(predicate)** trả **false**, còn **[].every(predicate)** trả **true**. “Mọi phần tử đều hợp lệ” có thể đúng về logic với tập rỗng; nhưng một đơn hàng không có dòng nào có thể không được phép checkout. Nếu yêu cầu là **có ít nhất một dòng và mọi dòng hợp lệ**, phải kiểm tra cả hai:

~~~ts
function canSubmit(lines: readonly OrderLine[]): boolean {
  return lines.length > 0 &&
    lines.every(line => line.selected && line.quantity > 0);
}
~~~

Đây chỉ là hợp đồng **minh họa**. Không nên tự coi mọi dòng bắt buộc selected trong ứng dụng thật. Mấu chốt là **chọn đúng ngữ nghĩa với tập rỗng**, không chỉ chuyển vòng **for** sang **every**.

## 10. Break, continue và nhiều tầng điều kiện

**break** và **continue** không sai. Chúng trở nên khó hiểu khi người đọc không biết **nhảy khỏi vòng nào** hoặc **phần logic nào bị bỏ qua**.

### 10.1. Guard clause thường đơn giản hóa vòng lặp

~~~ts
function selectedSkus(lines: readonly OrderLine[]): string[] {
  const skus: string[] = [];
  for (const line of lines) {
    if (!line.selected) continue;
    skus.push(line.sku);
  }
  return skus;
}
~~~

Đặt guard đầu vòng giúp giảm một tầng **if** bao quanh toàn bộ khối bên dưới. Nếu có nhiều guard liên tiếp, cần xét **thứ tự của chúng** vì các điều kiện validation, authorization hoặc side effect có thể phải được thực hiện cho cả những dòng bỏ qua.

### 10.2. Vòng lặp lồng nhau với break sai tầng

~~~ts
// Ví dụ cần xem lại khi chỉ muốn kiểm tra tồn tại ít nhất một match.
let matched = false;
for (const line of exampleLines) {
  for (const candidate of ["BOOK-A", "EBOOK"]) {
    if (line.sku === candidate) {
      matched = true;
      break; // Chỉ thoát vòng candidate.
    }
  }
}
~~~

**break** chỉ thoát vòng gần nhất, nên vòng **line** vẫn tiếp tục. Nếu điều cần biết chỉ là **có SKU nằm trong tập cho phép**, có thể dùng **Set** và **some**:

~~~ts
const allowedSkus = new Set(["BOOK-A", "EBOOK"]);
const matched = exampleLines.some(line => allowedSkus.has(line.sku));
~~~

Cách sau diễn đạt **ý định tồn tại** rõ hơn. Nhưng nếu code cũ cần tìm **tất cả** match, ghi nhận vị trí hoặc thực hiện side effect ở những dòng phía sau, **some** không tương đương. Thay đổi chỉ hợp lý khi hợp đồng thật sự là “có ít nhất một”.

### 10.3. Vòng lặp do chỉ số là hợp lý khi chỉ số có nghĩa

Nếu cần so sánh phần tử hiện tại với phần tử trước, thuật toán cửa sổ trượt hoặc duyệt ma trận, **for với chỉ số i** có thể tự nhiên hơn. Không nên dùng **for...of** rồi tự tạo biến đếm bổ sung nếu chính chỉ số là một phần quan trọng của thuật toán.

## 11. Vòng lặp lồng nhau: có thể làm mờ ý định và chi phí tính toán

Giả sử mỗi dòng trong đơn cần tìm thông tin trong danh mục:

~~~ts
type CatalogItem = Readonly<{
  sku: string;
  title: string;
}>;

function describeLinesSlow(
  lines: readonly OrderLine[],
  catalog: readonly CatalogItem[]
): string[] {
  const titles: string[] = [];

  for (const line of lines) {
    let found: CatalogItem | undefined;
    for (const item of catalog) {
      if (item.sku === line.sku) {
        found = item;
        break;
      }
    }
    if (!found) throw new Error("UNKNOWN_SKU");
    titles.push(found.title);
  }

  return titles;
}
~~~

Với **n** dòng và **m** sản phẩm trong danh mục, cách tìm tuyến tính bên trong mỗi lần duyệt có thể mất thời gian **O(n × m)** trong trường hợp xấu. Mã có thể đúng và đủ nhanh với danh mục nhỏ; chưa thể kết luận cần tối ưu nếu dữ liệu ít hoặc ít được gọi.

### 11.1. Lập chỉ mục có tên và xử lý khóa trùng

~~~ts
function indexCatalogBySku(
  catalog: readonly CatalogItem[]
): Map<string, CatalogItem> {
  const bySku = new Map<string, CatalogItem>();
  for (const item of catalog) {
    if (bySku.has(item.sku)) {
      throw new Error("DUPLICATE_CATALOG_SKU");
    }
    bySku.set(item.sku, item);
  }
  return bySku;
}

function describeLines(
  lines: readonly OrderLine[],
  catalog: readonly CatalogItem[]
): string[] {
  const bySku = indexCatalogBySku(catalog);
  return lines.map(line => {
    const item = bySku.get(line.sku);
    if (!item) throw new Error("UNKNOWN_SKU");
    return item.title;
  });
}
~~~

Lập index mất thời gian dự kiến **O(m)**, tra từng SKU dự kiến **O(1)** trung bình, tổng dự kiến **O(n + m)**. Đây là phân tích tiệm cận cho Map hash và dữ liệu phù hợp, **không phải cam kết thời gian chạy cụ thể**. Cách làm còn tốn **O(m)** bộ nhớ bổ sung. Nếu danh mục rất nhỏ, tạo Map có thể không đáng chi phí.

**Khác biệt hành vi cần chú ý:** vòng lặp cũ lấy **bản ghi đầu tiên** khi catalog có SKU trùng; phiên bản lập chỉ mục ở trên **từ chối SKU trùng**. Nếu catalog trùng là dữ liệu lỗi theo hợp đồng, đây là kiểm tra hữu ích nhưng cũng là **thay đổi hành vi** cần được xác nhận. Nếu refactoring phải giữ nguyên cách chọn bản ghi đầu, cần thiết kế index theo đúng chính sách đó và kiểm chứng bằng test.

### 11.2. Không tối ưu sai điểm nghẽn

Nếu catalog được lấy bằng một truy vấn SQL theo từng line, vấn đề lớn hơn có thể là **N+1 queries**, không phải cú pháp vòng lặp. Khi đó giải pháp có thể là **batch query** hoặc thay đổi cách truy vấn. Một vòng lặp nhìn gọn vẫn có thể thực hiện hàng nghìn lần I/O; cần xem profile và số request thực tế.

## 12. Sửa collection trong khi đang duyệt

Một lỗi khó nhận ra là vừa duyệt mảng theo chỉ số vừa **splice()** các phần tử:

~~~ts
const numbers = [1, 2, 4, 5];

for (let i = 0; i < numbers.length; i++) {
  if (numbers[i] % 2 === 0) {
    numbers.splice(i, 1);
  }
}

// Kết quả tình huống này là [1, 4, 5], không phải [1, 5].
~~~

Khi xóa **2**, phần tử **4** dịch sang vị trí hiện tại; **i++** khiến vòng lặp bỏ qua nó. Đây là một lỗi cụ thể do **điều khiển chỉ số và mutation tương tác**. Không phải mọi lần splice trong vòng lặp đều sai, nhưng người đọc phải hiểu chính xác cách chỉ số dịch chuyển.

### 12.1. Nếu mục đích là tạo danh sách mới

~~~ts
const original = [1, 2, 4, 5];
const onlyOdd = original.filter(value => value % 2 !== 0);

// original vẫn là [1, 2, 4, 5].
// onlyOdd là [1, 5].
~~~

**Filter** thể hiện ý định “chỉ giữ phần tử lẻ” và không sửa mảng đầu vào. Nếu nghiệp vụ yêu cầu **sửa mảng tại chỗ**, phải chọn thuật toán khác có hợp đồng rõ: ví dụ duyệt ngược với **splice** hoặc sử dụng cơ chế compaction. Không nên tự đổi từ in-place sang copy nếu các caller phụ thuộc cùng tham chiếu mảng.

### 12.2. Sort cũng có side effect

**Array.sort()** sắp xếp **tại chỗ**. Nếu chỉ muốn một danh sách để hiển thị, có thể sao chép mảng trước rồi sort. Nhưng nếu đầu vào cần bảo toàn thứ tự để xuất chứng từ, thay đổi sắp xếp hoặc dùng **Set** sẽ làm sai hợp đồng dù code nhìn ngắn hơn.

## 13. Vòng lặp bất đồng bộ: forEach không chờ Promise

Một kiểu lỗi phổ biến trong TypeScript/JavaScript là:

~~~ts
async function sendAllWrong(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  ids.forEach(async id => {
    await send(id);
  });
  // Hàm có thể hoàn tất trước khi send của các phần tử xong.
}
~~~

**forEach** không chờ các Promise mà callback async trả về. Nếu **send()** ném lỗi, lỗi có thể trở thành **Promise bị reject không được chờ**, thay vì được xử lý bởi lời gọi **sendAllWrong**. Điều này không chỉ khó đọc mà có thể làm sai cam kết **“đã gửi hết”** của use case.

### 13.1. Nếu phải xử lý tuần tự và dừng khi lỗi

~~~ts
async function sendAllSequentially(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  for (const id of ids) {
    await send(id);
  }
}
~~~

Lời gọi kế tiếp chỉ chạy khi lời gọi trước hoàn tất. **Thứ tự hoàn tất** sẽ theo thứ tự mảng nếu mỗi lời gọi thành công; khi **send** throw, vòng lặp dừng và Promise của hàm bị reject. Hợp đồng này phù hợp khi có phụ thuộc thứ tự hoặc muốn dừng ngay khi lỗi.

### 13.2. Nếu các tác vụ thật sự độc lập

~~~ts
async function sendAllConcurrently(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  await Promise.all(ids.map(id => send(id)));
}
~~~

**Promise.all** chờ mọi lời gọi thành công hoặc **reject khi gặp Promise lỗi đầu tiên**. Nhưng các lời gọi khác đã bắt đầu **không tự bị hủy** khi một lời gọi lỗi. Do đó cách này chỉ hợp lý khi các tác vụ độc lập, số lượng không gây quá tải và hợp đồng thất bại chấp nhận các tác dụng phụ đã khởi chạy. Nếu cần giới hạn đồng thời, có thể dùng **concurrency limiter/queue** có kiểm soát, không tự khởi chạy hàng chục nghìn I/O chỉ vì muốn loại một vòng for.

**Promise.all** giữ thứ tự phần tử trong mảng **kết quả**, nhưng **thứ tự hoàn tất và tác dụng phụ** có thể khác nhau. Nếu gọi cổng thanh toán, ghi log kiểm toán hoặc cập nhật trạng thái phải theo thứ tự, không được tự thay vòng tuần tự bằng parallel map.

### 13.3. Không thay vòng tuần tự bằng song song chỉ vì nhanh hơn

Nếu mỗi lần lặp đọc tồn kho và cập nhật cùng SKU, **chạy song song** có thể tạo race condition. Ngược lại, với nhiều yêu cầu đọc tài nguyên độc lập, việc chạy tuần tự có thể tăng latency không cần thiết. Sự lựa chọn liên quan **nghiệp vụ, giới hạn hạ tầng và nhất quán**, không chỉ độ đẹp của mã.

## 14. Vòng lặp với database, network và tác dụng phụ

Một vòng lặp có thể ngắn nhưng thực hiện rất nhiều I/O:

~~~ts
async function loadProductTitles(
  skus: readonly string[],
  repository: {
    findTitle(sku: string): Promise<string | null>;
  }
): Promise<string[]> {
  const titles: string[] = [];
  for (const sku of skus) {
    const title = await repository.findTitle(sku);
    if (title === null) throw new Error("UNKNOWN_SKU");
    titles.push(title);
  }
  return titles;
}
~~~

Code diễn đạt rõ ý định, nhưng nếu có 5.000 SKU, có thể dẫn đến **5.000 lần truy vấn**. Tối ưu có thể là truy vấn hàng loạt rồi map kết quả theo SKU, với chính sách về phần tử thiếu, trùng và thứ tự rõ ràng. Không nên coi việc thay cú pháp thành **map** là tối ưu I/O nếu vẫn gọi repository cho từng item.

### 14.1. Tính nguyên tử của một lô thao tác

Nếu vòng lặp vừa ghi đơn, giảm tồn kho và phát sự kiện cho từng dòng, cần xác định **đơn vị transaction**: một dòng hay toàn đơn? Chuyển sang nhiều hàm xử lý không tự đảm bảo rollback khi dòng thứ ba lỗi. Có thể cần transaction, outbox, idempotency hoặc cơ chế bù trừ phù hợp. **Tách vòng lặp để dễ hiểu** và **thiết kế nhất quán dữ liệu** là hai việc liên quan nhưng không thể thay thế nhau.

### 14.2. Logging có thể làm thay đổi thời gian và thứ tự

Ghi log bên trong vòng lặp giúp quan sát, nhưng không nên biến nó thành nguồn dữ liệu quyết định nghiệp vụ. Khi tách hoặc chạy song song, số log, thứ tự log và cách gắn **correlation ID** có thể đổi; test nên tập trung vào những side effect có hợp đồng, không khóa chặt mọi chi tiết triển khai không quan trọng.

## 15. Cân bằng độ rõ ràng với hiệu năng và bộ nhớ

Một vòng lặp đơn có thể vừa kiểm tra, vừa lọc, vừa tính nhiều thống kê trong **O(n)** thời gian và **O(k)** bộ nhớ cho kết quả. Nếu tách thành **validate → filter → map → reduce**, có thể tăng số lượt duyệt, số mảng trung gian và áp lực cấp phát. Cả hai cách có thể vẫn là **O(n)**, nhưng chi phí thực tế khác nhau.

| Lựa chọn | Lợi ích thường gặp | Chi phí hoặc rủi ro |
| --- | --- | --- |
| **for...of một lượt** | Ít cấp phát, giữ dễ thứ tự, hợp với streaming | Có thể gộp quá nhiều trách nhiệm |
| **filter/map/reduce nhiều pha** | Ý định từng phép rõ, dễ kết hợp với dữ liệu nhỏ | Duyệt nhiều lượt, mảng trung gian, dễ đổi thứ tự validation |
| **reduce accumulator object** | Có thể tổng hợp nhiều kết quả trong một lượt | Callback dễ phình thành khối nhánh khó đọc |
| **Map/Set** | Truy vấn theo khóa/tồn tại dễ diễn đạt và thường nhanh | Tốn bộ nhớ; trùng lặp và thứ tự cần hợp đồng rõ |
| **Xử lý bất đồng bộ tuần tự** | Giữ thứ tự, kiểm soát lỗi từng bước | Latency tăng khi các tác vụ độc lập |
| **Promise.all** | Tăng concurrency với tác vụ độc lập | Áp lực lên hệ thống ngoài, khó kiểm soát side effect và hủy |

Các con số về độ phức tạp là ước lượng theo mô hình thuật toán, **không đủ để chọn thiết kế cho mọi hệ thống**. Khi dữ liệu nhỏ, khả năng đọc hiểu có thể quan trọng hơn vài mảng tạm; khi xử lý hàng triệu dòng hoặc stream lớn, một lượt duyệt có thể là yêu cầu quan trọng. Dùng **profiling/benchmark trên dữ liệu đại diện** trước khi đánh đổi độ rõ để tối ưu.

### 15.1. Giữ đúng ngữ nghĩa của số học và đơn vị

Phép tính tiền cần biết số xu, đơn vị khối lượng, cách làm tròn và giới hạn số nguyên. Chuyển tổng sang **reduce** mà không bảo vệ overflow có thể làm sai tiền, đặc biệt khi dữ liệu lớn. **Refactoring cấu trúc không cấp quyền đổi chính sách số học.**

### 15.2. Streaming và tính ổn định của kết quả

Khi đầu vào là một iterator/stream không thể tua lại, **validate toàn bộ rồi filter rồi reduce** có thể không khả thi nếu không lưu dữ liệu lại. Một vòng lặp duy nhất với các bước được đặt tên vẫn có thể là phương án rõ và tiết kiệm bộ nhớ nhất. Nếu phải chặn kết quả cho tới khi mọi dữ liệu hợp lệ, cần lựa chọn buffering hoặc giao thức commit phù hợp.

## 16. Phân biệt vòng lặp khó hiểu với thuật toán phức tạp hợp lý

Không phải mọi vòng lặp nhiều nhánh đều là code smell. Một parser, bộ nén, thuật toán đồ thị hoặc state machine có thể cần biến trạng thái và nhiều nhánh vì **bản thân thuật toán có độ phức tạp không thể bỏ**.

Cần hỏi:

- Các nhánh có cùng phục vụ **một khái niệm thuật toán** hay đang trộn tác vụ nghiệp vụ không liên quan?
- Các biến trạng thái có tên và bất biến rõ không?
- Có thể tách thành các bước có nghĩa mà không làm luồng điều khiển bị phân mảnh không?
- Việc tách hàm có đòi truyền qua lại quá nhiều biến trung gian không?
- Có test cho điều kiện biên, thứ tự và độ phức tạp không?

### 16.1. Đôi khi đặt tên biến là cải thiện đủ lớn

Đổi **x**, **k**, **v** thành **line**, **selectedCount**, **lineTotalCents** hoặc tên thể hiện đơn vị có thể giúp người đọc ngay lập tức. Chưa chắc phải xây một **LoopProcessor**, **IterationManager** hay class mới. **Mức độ trừu tượng nhỏ nhất giải quyết được vấn đề** thường là lựa chọn tốt.

### 16.2. Đừng tạo trừu tượng để giấu một vòng lặp khó hiểu

~~~ts
class LoopProcessor {
  run(lines: readonly OrderLine[]): OrderSummary {
    return summarizeOrderLinesLegacy(lines);
  }
}
~~~

Lớp này chỉ chuyển tiếp sang vòng lặp cũ, không đặt tên được chính sách mới hoặc cô lập tác dụng phụ. Nó không làm rõ ý định; người bảo trì vẫn phải mở hàm gốc. **Extract Class** hữu ích khi có trách nhiệm độc lập và vòng đời riêng, không phải vì một method có từ khóa **for**.

## 17. Test và kiểm chứng sau khi refactoring

Sau khi thay bằng **summarizeOrderLines** ở phần 7, dùng cùng dữ liệu và kỳ vọng:

~~~ts
assert.deepEqual(summarizeOrderLines(exampleLines), {
  subtotalCents: 5_490,
  physicalUnits: 3,
  physicalSkus: ["BOOK-A", "BOOK-A"]
});

assert.deepEqual(summarizeOrderLines([]), {
  subtotalCents: 0,
  physicalUnits: 0,
  physicalSkus: []
});

assert.throws(
  () => summarizeOrderLines(invalidUnselected),
  /INVALID_ORDER_LINE/
);

assert.throws(
  () => summarizeOrderLines(tooLarge),
  /ORDER_TOTAL_OVERFLOW/
);
~~~

Đây là **test hành vi**, không phải test rằng code có dùng **for...of**, **reduce** hay số helper đúng một con số tùy ý. Kết quả và các bất biến mới là hợp đồng quan trọng.

### 17.1. Ma trận kiểm chứng nên cân nhắc

| Tình huống | Kỳ vọng |
| --- | --- |
| Danh sách rỗng | Kết quả rỗng/0 theo hợp đồng |
| Chỉ có dòng chưa chọn | Không tính vào subtotal, nhưng vẫn validation |
| Dòng digital được chọn | Tính vào tiền; không thêm physicalUnits/SKU |
| Hai dòng physical cùng SKU | Giữ cả hai lần xuất hiện nếu hợp đồng yêu cầu |
| Một dòng sai ở cuối mảng | Phát hiện lỗi dù các dòng trước đã tính được tạm thời |
| Tổng tiền vượt số nguyên an toàn | Ném lỗi, không trả tổng bị làm tròn sai |
| Mảng đầu vào được tái sử dụng | Dữ liệu ban đầu không bị sửa |
| Vòng lặp có break/continue | Không mất phần tử cần xử lý |
| Xử lý async | Kết quả chỉ được xác nhận sau khi công việc cần chờ hoàn tất |
| Dữ liệu rất lớn | Không phát sinh bộ nhớ/độ trễ vượt giới hạn được chấp nhận |

### 17.2. Dùng differential test một cách cẩn trọng

Khi refactoring một thuật toán cũ chưa hiểu hết, có thể chạy **cùng bộ dữ liệu** qua bản trước/sau và so sánh kết quả, lỗi và tác dụng phụ. Tuy nhiên, hai phiên bản cùng có một lỗi thì kết quả giống nhau **không chứng minh đúng yêu cầu**. Cần kết hợp **test theo hợp đồng nghiệp vụ**, characterization test và review logic.

### 17.3. Kiểm tra dữ liệu biến đổi hoặc trạng thái dùng chung

Nếu vòng lặp cũ sửa object đầu vào, refactoring sang **map** tạo object mới có thể thay đổi những caller phụ thuộc tham chiếu cũ. Cần kiểm tra **mutation**, thứ tự, số lần gọi callback và khả năng lỗi giữa chừng. Với code xử lý nhiều thread, worker hay request, thêm test concurrency ở tầng thực tế nếu trạng thái dùng chung có thể ảnh hưởng kết quả.

## 18. Quy trình đọc, đánh giá và cải thiện một vòng lặp

### Bước 1. Phát biểu đầu vào, đầu ra và các bất biến

Đừng bắt đầu bằng “đổi for thành reduce”. Viết thành câu: **“Từ các dòng đã chọn, tính subtotal và danh sách SKU vật lý theo thứ tự; mọi dòng phải hợp lệ.”**

### Bước 2. Gắn nhãn từng đoạn trong vòng

Đánh dấu **validation**, **filter**, **map**, **aggregate**, **search**, **mutation**, **I/O** và **error handling**. Nếu một nhánh làm nhiều việc không liên quan, đó là ứng viên tách hoặc đổi ranh giới.

### Bước 3. Tìm nơi kết quả phụ thuộc thứ tự

Kiểm tra **break**, **continue**, cập nhật chỉ số, **sort**, **Set**, thứ tự callback, xử lý ngoại lệ và lời gọi async. Hỏi hành vi nào được người dùng hoặc hệ thống ngoài quan sát.

### Bước 4. Viết test mô tả hành vi hiện tại và hành vi mong muốn

Tạo dữ liệu rỗng, lỗi, trùng, đầu/cuối mảng và tổng lớn; ghi nhận hành vi được chấp nhận. Nếu code cũ có bug, mô tả bug tách biệt với refactoring.

### Bước 5. Chọn refactoring nhỏ nhất

- **Rename Variable** khi thiếu tên và đơn vị.
- **Guard Clause/đổi cấu trúc điều kiện** khi nhánh lồng nhau khó đọc.
- **Extract Function** cho validation hoặc quy tắc có tên riêng.
- **filter/map/reduce/find/some/every** khi chúng thể hiện trực tiếp ý định.
- **for...of** khi cần một lượt duyệt rõ ràng hoặc thao tác tuần tự.
- **Map/Set** khi cần tìm theo khóa/tồn tại, với hợp đồng về trùng và thứ tự.
- **Batch I/O hoặc transaction** khi vấn đề chính là số truy vấn hoặc tính nhất quán.

### Bước 6. Chạy test, type-check và đọc lại độ phức tạp

Kiểm tra không có side effect bị bỏ, lỗi được xử lý khác ngoài ý muốn, hoặc số lượt duyệt tăng quá mức. Cân nhắc điểm nóng bằng profile thay vì phỏng đoán.

### Bước 7. Đánh giá bằng một thay đổi tiếp theo

Ví dụ thêm yêu cầu “chỉ SKU vật lý được chọn mới được lên kế hoạch giao”. Người sửa có tìm ngay điều kiện liên quan không? Có ít phải mô phỏng luồng vòng lặp hơn không? Các test có chỉ ra điều kiện bị quên không? Đây là tín hiệu chất lượng thiết kế thực tế.

## 19. Liên hệ với các code smell khác của học phần

| Code smell | Vòng lặp có thể liên quan như thế nào? | Kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Vòng lặp chứa nhiều đoạn xử lý và nhánh dài | Có những bước nghiệp vụ có tên để trích xuất không, hay chia quá nhỏ sẽ làm luồng bị phân mảnh? |
| **Large Class** | Một service chứa nhiều vòng lặp xử lý các nhóm dữ liệu không liên quan | Các phép xử lý có cùng trách nhiệm và lý do thay đổi không? |
| **Duplicate Code** | Nhiều chỗ có vòng lọc/tính cùng quy tắc nhưng điều kiện lệch nhau | Chúng có cùng **tri thức nghiệp vụ** không hay chỉ giống cú pháp? |
| **Feature Envy** | Vòng lặp ở service ngoài liên tục đọc và sửa dữ liệu nội bộ của entity | Hành vi có thuộc entity/value object hay use case đang điều phối nhiều đối tượng? |
| **Shotgun Surgery** | Một quy tắc thay đổi buộc sửa nhiều vòng lặp ở controller, service và batch job | Có thể tập trung **một nguồn quyết định** mà vẫn giữ các biên hợp lệ không? |

Vòng lặp khó hiểu cũng có thể xuất hiện cùng **Mutable Data** khi nhiều biến tích lũy hoặc object dùng chung bị sửa qua các giai đoạn. Nếu đưa helper ra ngoài mà vẫn sửa state chung, rủi ro có thể vẫn còn. Refactoring đúng phải làm rõ **quyền sở hữu, vòng đời và tác dụng phụ**, không chỉ hình thức lặp.

### 19.1. Không áp dụng DRY quá sớm

Hai vòng lặp giống nhau về cú pháp nhưng một vòng tính giá giao hàng còn vòng khác tính hoa hồng có thể có **chính sách và lý do thay đổi riêng**. Ép chúng vào một **UniversalLoopProcessor** với nhiều cờ có thể tạo trừu tượng sai. Chỉ gom logic khi có bằng chứng rằng hai nơi đang giữ **cùng một quy tắc**.

## 20. Đánh giá bằng chỉ số, lịch sử sửa đổi và phản hồi người đọc

| Quan sát | Gợi ý điều gì? | Giới hạn |
| --- | --- | --- |
| Số nhánh, mức lồng của vòng | Công đọc hiểu có thể cao | Thuật toán phức tạp có thể cần nhánh hợp lý |
| Số accumulator và cờ mutable | Có nhiều trách nhiệm hoặc trạng thái khó theo dõi? | Một lượt duyệt nhiều thống kê có thể hiệu quả |
| Số **break/continue** | Nguy cơ bỏ qua bước hoặc khó hiểu điểm dừng | Guard clause đơn giản có thể dùng continue rất tốt |
| Số lần duyệt collection | Chi phí CPU/bộ nhớ có tăng sau refactor? | Vài lượt duyệt trên dữ liệu nhỏ không thành vấn đề |
| Số truy vấn/HTTP call trong vòng | Có N+1 hoặc I/O không cần thiết? | Một số yêu cầu thật sự đòi tuần tự |
| Số lỗi off-by-one, missing item, mutation | Có bằng chứng về hành vi khó kiểm soát? | Lỗi còn phụ thuộc validation và test |
| Các file cùng sửa khi đổi chính sách | Quy tắc đang bị lặp hoặc phân tán? | Một thay đổi có thể cần cập nhật nhiều hợp đồng bình thường |
| Thời gian xác định nơi sửa và review | Ý định có dễ hiểu hơn sau refactor? | Phụ thuộc kinh nghiệm và độ khó yêu cầu |
| Profile CPU/memory với dữ liệu thực | Có điểm nóng về vòng lặp không? | Benchmark vi mô không luôn phản ánh sản phẩm |

Không có ngưỡng phổ quát “vòng lặp trên 15 dòng là smell” hoặc “nhiều hơn một vòng là thiết kế kém”. Chỉ số giúp **ưu tiên điều tra**; quyết định dựa trên hợp đồng và bằng chứng sử dụng.

## 21. Bài tập thực hành và lời giải gợi ý

### Bài 1. Một vòng lặp làm ba việc

~~~ts
function inspectScores(scores: readonly number[]): {
  passed: number[];
  total: number;
} {
  const passed: number[] = [];
  let total = 0;
  for (const score of scores) {
    if (score >= 0) total += score;
    if (score >= 50) passed.push(score);
  }
  return { passed, total };
}
~~~

**Câu hỏi:** Có nên đổi thành **filter + reduce**?

**Gợi ý:** Trước tiên đặt tên cho hai ý định: **tổng điểm không âm** và **danh sách điểm đạt**. Có thể tách thành hai phép lọc/tổng hợp nếu dữ liệu nhỏ, hoặc giữ vòng một lượt khi hiệu năng quan trọng. Cần làm rõ điểm âm là dữ liệu lỗi hay chỉ bị bỏ khỏi tổng; nếu là lỗi, đổi thành throw là **thay đổi hành vi**, không chỉ refactoring.

### Bài 2. Tập rỗng và every

Ứng dụng có:

~~~ts
const isAllReady = tasks.every(task => task.ready);
~~~

**Câu hỏi:** Khi **tasks = []**, giá trị là gì? Điều đó có luôn phù hợp để bật nút “Hoàn tất” không?

**Gợi ý:** **every** trả **true** với mảng rỗng. Nếu nghiệp vụ chỉ cho hoàn tất khi **có ít nhất một task** và tất cả đều sẵn sàng, cần thêm **tasks.length > 0**. Không được thay một vòng kiểm tra có điều kiện **non-empty** bằng every rồi bỏ sót hợp đồng.

### Bài 3. Break ở sai tầng

Hai vòng lặp lồng nhau tìm xem có dòng nào có SKU được cho phép. Sau khi match, **break** chỉ thoát vòng danh sách SKU, nhưng vòng dòng vẫn chạy.

**Gợi ý:** Nếu kết quả chỉ là boolean và predicate không có side effect, dùng **Set** và **some** để diễn đạt “tồn tại”. Nếu cần trả mọi match hoặc giữ dữ liệu theo thứ tự, chọn phép xử lý tương ứng; không dùng some vì chỉ muốn mã ngắn.

### Bài 4. Xóa phần tử trong vòng for

Vì sao đoạn **splice()** trong phần 12 có thể bỏ qua số **4** sau khi xóa số **2**?

**Gợi ý:** Vì phần tử sau dịch trái nhưng chỉ số **i** vẫn tăng. Nếu mục tiêu tạo mảng mới, **filter** rõ hơn. Nếu bắt buộc sửa tại chỗ, có thể duyệt ngược hoặc điều chỉnh chỉ số với test phù hợp.

### Bài 5. Async forEach

Một use case gọi:

~~~ts
invoiceIds.forEach(async id => {
  await sendInvoice(id);
});
return { sent: invoiceIds.length };
~~~

**Câu hỏi:** Vì sao API có thể báo “đã gửi” quá sớm?

**Gợi ý:** **forEach** không chờ Promise của callback. Nếu phải hoàn tất theo thứ tự, dùng **for...of + await**; nếu độc lập, dùng cơ chế chờ tất cả phù hợp như **Promise.all** và xác định cách xử lý lỗi, giới hạn concurrency và side effect. Không được tự cho rằng **Promise.all** rollback các lần gửi đã thành công.

### Bài 6. Hai danh mục có SKU trùng

Vòng lặp cũ tìm catalog item đầu tiên có cùng SKU. Phiên bản mới chuyển catalog sang **Map** và **set** từng bản ghi, khiến bản ghi cuối thắng.

**Gợi ý:** Đây là thay đổi hành vi do cách xử lý trùng khóa. Nếu SKU phải duy nhất, xác nhận quy tắc rồi test từ chối duplicate. Nếu dữ liệu hợp lệ có duplicate và cần “đầu tiên”, tạo index có điều kiện chỉ set khi chưa có khóa. **Map không tự bảo toàn chính sách trùng của vòng lặp cũ**.

### Bài 7. Vòng lặp tính tổng tiền

Một lập trình viên thay vòng tính subtotal thành:

~~~ts
const subtotal = lines
  .filter(line => line.selected)
  .reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
~~~

**Câu hỏi:** So với hợp đồng của ví dụ chính, những kiểm chứng nào có thể bị mất?

**Gợi ý:** Mất validation cho dòng không chọn, bỏ kiểm tra số nguyên an toàn, không tạo physicalUnits/SKU và có thể làm người đọc nhầm rằng tiền client gửi đã đáng tin cậy. Công thức ngắn không đủ; cần bảo toàn toàn bộ đầu ra và bất biến hoặc tách các phép xử lý có tên và test.

### Bài 8. Khi nào giữ một lượt duyệt?

Một dịch vụ xử lý stream có hàng triệu dòng. Nó phải kiểm tra từng dòng và tổng hợp ba số liệu trước khi ghi một bản kết quả; không thể tua lại stream.

**Gợi ý:** Giữ **for...of/for await...of** một lượt, với tên biến và helper rõ, có thể phù hợp hơn dựng ba mảng trung gian. Cần phân biệt stream đồng bộ/bất đồng bộ, xử lý lỗi, giới hạn bộ nhớ, và bảo đảm không commit kết quả chưa đầy đủ nếu một dòng sai.

## 22. Tổng kết

**Vòng lặp khó hiểu là dấu hiệu khi cách điều khiển lặp che khuất mục đích của phép xử lý.** Một khối code có thể đúng nhưng khó sửa vì nhiều nhiệm vụ, nhánh rẽ, biến tích lũy và tác dụng phụ bị đặt lẫn nhau. Tuy vậy, một **for...of** rõ ràng hoặc một thuật toán một lượt có nhiều giá trị tích lũy **không tự động là code smell**.

Hãy bắt đầu từ **đầu vào, đầu ra, bất biến, thứ tự và tác dụng phụ**. Đặt tên cho các hành động như kiểm tra, lọc, biến đổi, tổng hợp và tìm kiếm; viết test cho kết quả, trường hợp biên, trùng lặp, số học và lỗi. Sau đó chọn **Extract Function, guard clause, map/filter/reduce, find/some/every, Map/Set hoặc vẫn giữ vòng lặp hiện có** tùy ý định và mức độ phức tạp thực. Với I/O và async, phải kiểm tra **thứ tự chờ, concurrency, transaction và giới hạn tải**, vì thay cú pháp chưa chắc thay được hành vi.

**Refactoring tốt không phải xóa hết vòng lặp, mà là làm người đọc nhận ra ngay phép xử lý đang bảo vệ quy tắc nào, thay đổi ở đâu và kiểm chứng ra sao.** Số dòng, số helper hay việc dùng lập trình hàm chỉ là phương tiện; **khả năng bảo trì và tính đúng đắn được xác nhận bằng ngữ cảnh cùng test** mới là mục tiêu.
