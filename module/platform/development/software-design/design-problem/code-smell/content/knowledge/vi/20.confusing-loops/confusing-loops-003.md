# Tách các bước xử lý khi cần hiểu riêng từng mục đích

> **Chương:** Vòng lặp khó hiểu (Confusing Loops)  
> **Trọng tâm:** Khi một vòng lặp vừa lọc, tính toán, cập nhật trạng thái, dựng dữ liệu đầu ra và gọi dịch vụ ngoài, người đọc rất khó nhận biết mục đích của từng đoạn cũng như tác động của việc thay đổi thứ tự. Hãy xác định các bước có ý nghĩa riêng, kiểm chứng phụ thuộc dữ liệu và hành vi quan sát được trước khi quyết định tách thành nhiều lượt duyệt, helper có tên hoặc một pipeline rõ ràng. Mục tiêu là cải thiện khả năng bảo trì, không phải cấm vòng lặp hay tự động thay mọi **for** bằng **map/filter/reduce**.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Nhận diện vòng lặp khó hiểu vì **trộn nhiều mục đích** như validation, lọc, tích lũy, biến đổi, phát hiện bất thường và tác dụng phụ.
2. Phân tích **đường đi dữ liệu và sự phụ thuộc giữa các bước** để quyết định khi nào tách thành nhiều lượt duyệt là an toàn, khi nào nên giữ một lượt duyệt nhưng trích xuất các thao tác có tên.
3. Bảo toàn **thứ tự kết quả, điều kiện bỏ qua, dừng sớm, thời điểm phát lỗi, trạng thái mutable và thứ tự side effect** khi refactoring.
4. Chọn giữa **Split Loop**, **Extract Function**, **Replace Loop with Pipeline**, **Introduce Explaining Variable**, truy vấn có tên hoặc giữ nguyên vòng lặp dựa trên mục đích và đặc điểm tải.
5. Dùng test, đo đạc hiệu năng và ngữ cảnh nghiệp vụ để đánh giá refactoring thay vì áp quy tắc máy móc theo số lệnh hoặc số dòng.

## 1. Vòng lặp khó hiểu không đồng nghĩa vòng lặp dài

Vòng lặp là cách tự nhiên để xử lý một tập dữ liệu. Một vòng lặp có hai mươi dòng nhưng giữ một **bất biến thuật toán** rõ ràng có thể dễ hiểu hơn ba vòng lặp mỗi vòng năm dòng nhưng phải truyền nhiều trạng thái trung gian.

Vấn đề xuất hiện khi một vòng lặp trở thành nơi **nhiều quyết định khác trách nhiệm** được xen vào nhau. Để hiểu một kết quả, người đọc phải lần theo nhiều biến tích lũy, điều kiện **continue**, **break**, những mảng đầu ra và các thao tác có tác dụng phụ trong cùng một luồng.

~~~typescript
for (const line of orderLines) {
  if (line.quantity <= 0) {
    issues.push({ sku: line.sku, reason: "NON_POSITIVE_QUANTITY" });
    continue;
  }

  subtotalVnd += line.unitPriceVnd * line.quantity;
  if (line.taxable) {
    taxableSubtotalVnd += line.unitPriceVnd * line.quantity;
  }
  if (line.inventoryAvailable < line.quantity) {
    shortages.push({
      sku: line.sku,
      missingUnits: line.quantity - line.inventoryAvailable
    });
  }
  previewRows.push({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: line.unitPriceVnd * line.quantity
  });
}
~~~

Vòng lặp trên làm **ít nhất bốn việc**: phân loại dòng không hợp lệ, tính tổng, kiểm tra tồn kho và dựng dữ liệu xem trước. Từng thao tác không khó. Khó khăn là khi sửa một việc, developer phải kiểm tra những điều kiện và trạng thái của các việc khác.

Tuy vậy, nó **chưa chắc cần tách ngay**: nếu dữ liệu chỉ đọc được một lần, giới hạn bộ nhớ nghiêm ngặt, hoặc các thao tác phải xảy ra theo thứ tự từng phần tử, giữ một lượt duyệt có thể đúng hơn. Chẩn đoán cần thêm **ngữ cảnh thực thi và test**.

### 1.1. Một vòng lặp gắn kết vẫn có thể giữ nguyên

~~~typescript
function sumQuantities(
  lines: readonly Readonly<{ quantity: number }>[]
): number {
  let total = 0;
  for (const line of lines) {
    total += line.quantity;
  }
  return total;
}
~~~

Đây là một lượt **tích lũy** duy nhất: một mục đích, một biến trạng thái và không có tác dụng phụ ra bên ngoài. Thay bằng **reduce** có thể phù hợp quy ước nhóm, nhưng không tự động cải thiện độ đúng hay độ rõ.

### 1.2. “Tách các bước” có ít nhất ba nghĩa khác nhau

| Cách làm | Thay đổi cấu trúc | Khi nào phù hợp |
| --- | --- | --- |
| **Split Loop** | Một vòng lặp làm nhiều nhiệm vụ được thay bằng **nhiều lượt duyệt**, mỗi lượt có một mục đích. | Nguồn dữ liệu có thể duyệt lại, các bước tương đối độc lập và kết quả dễ xác minh. |
| **Extract Function trong cùng loop** | Giữ một lượt duyệt nhưng chuyển hành vi thành những hàm có tên. | Cần giữ thứ tự xử lý theo từng item hoặc nguồn chỉ đọc một lần. |
| **Pipeline** | Diễn đạt bước lọc, biến đổi, nhóm hoặc tổng hợp bằng hàm và các collection trung gian. | Dữ liệu dạng collection, mỗi bước có ngữ nghĩa rõ; chi phí trung gian chấp nhận được. |

Ba cách này không luôn tương đương. Chọn sai có thể làm thay đổi thời điểm phát lỗi, thứ tự ghi dữ liệu hoặc khả năng hoạt động với stream.

## 2. Phân tích mục đích của từng phần trong vòng lặp

Trước khi xóa hoặc di chuyển dòng lệnh, thử gắn tên cho **đầu ra** và **quyết định** của từng phần.

| Mục đích | Ví dụ trong vòng lặp | Kết quả cần giữ |
| --- | --- | --- |
| **Validation/phân loại** | **quantity <= 0**, ghi issue, bỏ qua. | Tập dòng được chấp nhận và danh sách lỗi theo hợp đồng. |
| **Filtering** | Chỉ dùng dòng đạt điều kiện. | Những item nào còn lại, thứ tự còn lại. |
| **Aggregation** | Cộng **subtotalVnd** hoặc đếm số lượng. | Tổng đúng và quy tắc làm tròn/đơn vị. |
| **Searching** | Tìm item đầu tiên vi phạm. | Item nào được chọn và có dừng sớm không. |
| **Transformation** | Tạo **previewRows** từ item hợp lệ. | Shape, nội dung và thứ tự đầu ra. |
| **Partitioning** | Chia vào nhóm thiếu hàng/đủ hàng. | Quy tắc phân nhóm, khả năng một item thuộc nhiều nhóm. |
| **Mutation** | Sửa field hoặc mảng đầu vào. | Quyền sở hữu state và tác động đến alias khác. |
| **I/O/side effect** | Ghi DB, gọi mạng, phát event hoặc log. | Thứ tự, số lần thực hiện, lỗi một phần, retry và idempotency. |

Nếu một vòng lặp trộn nhiều hàng trong bảng, hãy hỏi: **các công việc này có cần biết kết quả của nhau trong từng lượt không?** Nếu không, đó là ứng viên tách theo mục đích.

### 2.1. Bắt đầu bằng biến đầu ra và đường ghi

~~~typescript
const accepted: Item[] = [];
const warnings: Warning[] = [];
let total = 0;
let highest = Number.NEGATIVE_INFINITY;

for (const item of items) {
  // ...
}
~~~

Nhiều biến đầu ra là một **manh mối**, nhưng không phải bằng chứng đủ. Một thuật toán một lượt duyệt trả về nhiều thống kê có thể cố tình giữ **cùng một tập dữ liệu và cùng một invariant**, và tách thành nhiều lượt không đáng giá.

Hãy xem biến nào **được ghi bởi nhánh nào**, **được đọc sau đó bởi bước nào**, và có **phụ thuộc ngầm** vào thứ tự các lệnh hay không.

### 2.2. Đừng chỉ nhìn số lệnh **if**

Một thuật toán parser có nhiều **if**, **switch**, **continue** và biến trạng thái nhưng vẫn chỉ thực hiện **một mục đích: phân tích token theo grammar**. Tách những nhánh của automaton thành nhiều lượt duyệt độc lập có thể phá ý nghĩa.

Ngược lại, một vòng lặp chỉ mười dòng vừa cập nhật DB vừa gửi email có thể cần tách **trách nhiệm** dù số nhánh rất ít.

### 2.3. Đặt tên theo *quyết định*, không theo hình dạng vòng lặp

Tên như **loop1**, **processItems**, **handleData** không làm rõ mục đích. Những tên như **classifyOrderLines**, **calculateSubtotals**, **findInventoryShortages** và **buildPreviewRows** cho thấy mỗi bước quyết định điều gì và trả về gì.

Tên có ích nhất khi nó phản ánh **hợp đồng nghiệp vụ được kiểm chứng**. Đừng gọi một hàm **validateAllLines** nếu nó chỉ kiểm tra quantity dương mà không kiểm tra SKU, giá và quyền mua.

## 3. Khi nào việc trộn mục đích tạo code smell thực sự?

Hãy tìm **hậu quả bảo trì có thể giải thích được**, thay vì kết luận từ hình dạng.

### 3.1. Thay đổi một quy tắc làm chạm phần không liên quan

Ví dụ một yêu cầu mới cho phép quantity = 0 ở dòng sản phẩm tặng kèm. Khi sửa điều kiện lọc, developer phải kiểm tra cả subtotal, tồn kho, preview và xử lý cảnh báo vì tất cả nằm trong một vòng lặp.

Nếu các bước có trách nhiệm riêng, tách **phân loại dòng hợp lệ** có thể làm các bước còn lại chỉ tiếp nhận **dữ liệu đã được chấp nhận**, giảm phạm vi suy luận.

### 3.2. Biến tạm có nhiều vai trò

~~~typescript
let value = 0;
for (const item of items) {
  value = item.unitPriceVnd * item.quantity;
  subtotalVnd += value;
  if (item.taxable) {
    value = Math.floor(value * taxRate);
    taxVnd += value;
  }
}
~~~

**value** ban đầu là thành tiền dòng, sau đó thành tiền thuế dòng; đọc tiếp dễ nhầm ý nghĩa. Có thể chỉ cần tách **lineTotalVnd** và **lineTaxVnd** với tên riêng, không nhất thiết tạo nhiều loop.

Đây là nơi **Split Temporary Variable** hoặc **Introduce Explaining Variable** thường có giá trị trước khi thay cấu trúc lớn.

### 3.3. Nhiều lệnh **continue** che tập dữ liệu thực

~~~typescript
for (const learner of learners) {
  if (!learner.active) continue;
  if (learner.isDeleted) continue;
  if (!learner.hasConsent) continue;
  // Tính điểm và dựng báo cáo...
}
~~~

Để biết ai xuất hiện trong báo cáo, phải đọc hết các guard. Một hàm **selectReportableLearners** có contract rõ có thể làm tập dữ liệu đầu vào của bước tính toán dễ hiểu hơn.

Nhưng nếu tập điều kiện chỉ được dùng một nơi và rất ngắn, giữ các guard ngay đầu loop cũng có thể rõ ràng. **Không tách chỉ để giấu điều kiện ở một file khác.**

### 3.4. Tác dụng phụ nằm xen với phép tính

~~~typescript
for (const request of requests) {
  await repository.save(request);
  const amount = calculateAmount(request);
  await notification.send(request.id, amount);
}
~~~

Ở đây quyết định cần kiểm chứng trước là **hợp đồng thực thi**: save phải thành công trước calculate/send? Nếu calculate thất bại thì request đã được ghi? Notification có thể gửi trùng khi retry không? Tách thành ba lượt **save all → calculate all → notify all** có thể làm thay đổi hành vi nghiêm trọng.

**Cần hiểu tác dụng phụ trước khi chia loop.**

## 4. Ví dụ xuyên suốt: rà soát dòng đơn hàng

Giả sử một hệ thống bán tài liệu học tập tạo **bản xem trước đơn hàng** từ các dòng sản phẩm và kiểm tra các bất thường. Một vòng lặp đang làm bốn việc:

1. Ghi nhận dòng có số lượng không hợp lệ.
2. Tính subtotal và subtotal của nhóm hàng chịu thuế.
3. Xác định dòng thiếu tồn kho.
4. Dựng danh sách dòng cho giao diện xem trước.

### 4.1. Hợp đồng minh họa

Để so sánh refactoring có căn cứ, bài học dùng các giả định:

- **OrderLine** có SKU, **quantity**, **unitPriceVnd**, **inventoryAvailable** và **taxable**.
- Input của ví dụ đã được kiểm tra ở ranh giới: SKU không rỗng, **unitPriceVnd** và **inventoryAvailable** là số nguyên không âm trong phạm vi xử lý; riêng **quantity** có thể không dương để được ghi issue.
- Dòng có **quantity <= 0** bị loại khỏi subtotal, kiểm tra tồn kho và preview; nó tạo issue với reason **NON_POSITIVE_QUANTITY**.
- Dòng có **quantity > 0** được giữ **nguyên thứ tự input**; ví dụ giả định không có yêu cầu gộp SKU trùng.
- Subtotal = tổng **unitPriceVnd × quantity** của các dòng hợp lệ.
- Taxable subtotal chỉ tính những dòng hợp lệ có **taxable = true**; bài chưa tính số tiền thuế hay luật làm tròn thuế.
- Nếu **inventoryAvailable < quantity**, tạo shortage với **missingUnits = quantity - inventoryAvailable**. Thiếu hàng **không tự loại** dòng khỏi preview hoặc subtotal.
- Hàm đồng bộ, chỉ đọc input và trả dữ liệu mới; không ghi database, không gọi dịch vụ ngoài và không làm thay đổi mảng đầu vào.

Đây là **hợp đồng giả định để học cách tách vòng lặp**, không phải đặc tả thương mại chung. Với hệ thống thực, cần xác nhận cách xử lý SKU trùng, số lượng âm, tiền tệ, tồn kho tại thời điểm báo giá và số nguyên vượt phạm vi an toàn.

### 4.2. Kiểu dữ liệu rõ ràng

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  inventoryAvailable: number;
  taxable: boolean;
}>;

type LineIssue = Readonly<{
  sku: string;
  reason: "NON_POSITIVE_QUANTITY";
}>;

type InventoryShortage = Readonly<{
  sku: string;
  missingUnits: number;
}>;

type PreviewRow = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type OrderReview = Readonly<{
  subtotalVnd: number;
  taxableSubtotalVnd: number;
  issues: readonly LineIssue[];
  shortages: readonly InventoryShortage[];
  previewRows: readonly PreviewRow[];
}>;
~~~

Chữ **Readonly** hạn chế ghi qua những biến TypeScript có kiểu này, nhưng **không tự đóng băng object tại runtime**. Ví dụ chỉ xét input ổn định trong suốt một lời gọi đồng bộ; nếu consumer có thể sửa cùng object qua alias, cần xử lý ownership/snapshot riêng.

### 4.3. Trước refactoring: một lượt duyệt, bốn đầu ra

~~~typescript
function reviewOrderBefore(
  lines: readonly OrderLine[]
): OrderReview {
  const issues: LineIssue[] = [];
  const shortages: InventoryShortage[] = [];
  const previewRows: PreviewRow[] = [];
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of lines) {
    if (line.quantity <= 0) {
      issues.push({
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      });
      continue;
    }

    const lineTotalVnd = line.unitPriceVnd * line.quantity;
    subtotalVnd += lineTotalVnd;

    if (line.taxable) {
      taxableSubtotalVnd += lineTotalVnd;
    }

    if (line.inventoryAvailable < line.quantity) {
      shortages.push({
        sku: line.sku,
        missingUnits: line.quantity - line.inventoryAvailable
      });
    }

    previewRows.push({
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    });
  }

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages,
    previewRows
  };
}
~~~

**Đọc kỹ trước khi sửa:**

| Khối | Mục đích | Đầu vào cần | Đầu ra/biến thay đổi |
| --- | --- | --- | --- |
| **if (quantity <= 0)** | Phân loại và bỏ dòng không hợp lệ. | quantity, sku. | issues; quyết định **continue**. |
| **lineTotal/subtotal** | Tính thành tiền và tổng. | quantity, unitPriceVnd. | subtotalVnd. |
| **if (taxable)** | Tổng phần thuộc nhóm chịu thuế. | taxable, lineTotalVnd. | taxableSubtotalVnd. |
| **if (inventoryAvailable < quantity)** | Phát hiện thiếu tồn kho. | quantity, inventoryAvailable, sku. | shortages. |
| **previewRows.push(...)** | Biến đổi dữ liệu trình bày. | sku, quantity, lineTotalVnd. | previewRows. |

Một dòng không hợp lệ sẽ được thêm vào **issues**, sau đó **không** đi qua bốn bước còn lại. Một dòng thiếu tồn kho vẫn được tính vào subtotal và vẫn xuất hiện ở preview. Đây là hai hành vi dễ bị đổi sai khi di chuyển **continue** hoặc **filter**.

### 4.4. Một dữ liệu cụ thể để dự đoán kết quả

~~~typescript
const exampleLines: readonly OrderLine[] = [
  {
    sku: "BOOK-A", quantity: 2, unitPriceVnd: 100_000,
    inventoryAvailable: 5, taxable: true
  },
  {
    sku: "VIDEO-B", quantity: 3, unitPriceVnd: 50_000,
    inventoryAvailable: 1, taxable: false
  },
  {
    sku: "BOOK-C", quantity: 0, unitPriceVnd: 70_000,
    inventoryAvailable: 7, taxable: true
  }
];
~~~

Kết quả mong đợi:

| Kết quả | Giá trị | Giải thích |
| --- | --- | --- |
| **subtotalVnd** | **350.000** | BOOK-A: 200.000; VIDEO-B: 150.000; BOOK-C bị loại. |
| **taxableSubtotalVnd** | **200.000** | Chỉ BOOK-A là taxable trong các dòng hợp lệ. |
| **issues** | BOOK-C – NON_POSITIVE_QUANTITY | quantity = 0. |
| **shortages** | VIDEO-B – thiếu 2 đơn vị | Cần 3, tồn 1. |
| **previewRows** | BOOK-A rồi VIDEO-B | Giữ thứ tự và giữ cả dòng thiếu tồn kho. |

Khi refactor, kết quả này là **một bằng chứng kiểm tra hành vi**, không đủ để chứng minh tất cả input đều tương đương.

## 5. Chọn ranh giới: phân loại trước, rồi xử lý theo mục đích

Với hàm **đồng bộ, không có tác dụng phụ và input có thể duyệt lại** ở mục 4, các phần sau có thể được diễn đạt thành:

~~~text
OrderLine[]
   |
   v
classifyLines
   |------------------------> issues
   |
   v
accepted lines
   |-----------> calculateTotals
   |-----------> findInventoryShortages
   |-----------> buildPreviewRows
                         |
                         v
                    OrderReview
~~~

Điểm thay đổi quan trọng: **bước phân loại quyết định tập đầu vào hợp lệ một lần**, các bước còn lại không cần tự lặp điều kiện quantity.

### 5.1. Tách bước phân loại

~~~typescript
type ClassifiedLines = Readonly<{
  accepted: readonly OrderLine[];
  issues: readonly LineIssue[];
}>;

function classifyLines(
  lines: readonly OrderLine[]
): ClassifiedLines {
  const accepted: OrderLine[] = [];
  const issues: LineIssue[] = [];

  for (const line of lines) {
    if (line.quantity <= 0) {
      issues.push({
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      });
    } else {
      accepted.push(line);
    }
  }

  return { accepted, issues };
}
~~~

Hàm này **phân loại theo đúng một quy tắc quantity đã được xác nhận**, không tự ý bổ sung validation khác. **accepted** chứa tham chiếu tới các **OrderLine** gốc, không clone từng object; trong ví dụ các bước chạy đồng bộ và chỉ đọc nên điều này phù hợp. Nếu caller có thể mutate input song song hoặc giữ alias, phải xem lại ranh giới snapshot.

### 5.2. Tách phép tính tổng

~~~typescript
type OrderTotals = Readonly<{
  subtotalVnd: number;
  taxableSubtotalVnd: number;
}>;

function calculateTotals(
  accepted: readonly OrderLine[]
): OrderTotals {
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of accepted) {
    const lineTotalVnd = line.unitPriceVnd * line.quantity;
    subtotalVnd += lineTotalVnd;
    if (line.taxable) {
      taxableSubtotalVnd += lineTotalVnd;
    }
  }

  return { subtotalVnd, taxableSubtotalVnd };
}
~~~

**Vì sao vẫn giữ hai phép cộng trong cùng loop?** Chúng cùng phục vụ **một mục đích tính toán các tổng tiền**, dùng cùng **lineTotalVnd** và cùng thứ tự dòng. Tách thành hai lượt chỉ để có “mỗi loop một biến” chưa chắc dễ hiểu hoặc tiết kiệm hơn.

### 5.3. Tách phát hiện thiếu tồn kho

~~~typescript
function findInventoryShortages(
  accepted: readonly OrderLine[]
): readonly InventoryShortage[] {
  const shortages: InventoryShortage[] = [];

  for (const line of accepted) {
    if (line.inventoryAvailable < line.quantity) {
      shortages.push({
        sku: line.sku,
        missingUnits: line.quantity - line.inventoryAvailable
      });
    }
  }

  return shortages;
}
~~~

Hàm này **không loại dòng** khỏi phép tính giá. Nó chỉ **báo tình trạng tồn kho**; hành vi xử lý tiếp (cho phép đặt trước, chặn checkout, thông báo thiếu hàng) thuộc use case khác và cần yêu cầu riêng.

### 5.4. Tách biến đổi dữ liệu xem trước

~~~typescript
function buildPreviewRows(
  accepted: readonly OrderLine[]
): readonly PreviewRow[] {
  return accepted.map(line => ({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: line.unitPriceVnd * line.quantity
  }));
}
~~~

Ở đây **map** diễn đạt rõ **mỗi đầu vào hợp lệ sinh đúng một dòng đầu ra**, giữ thứ tự. Nếu việc tạo preview có gọi HTTP/DB hoặc hiệu ứng phụ, không được tự cho rằng **map** thuần là đủ.

### 5.5. Hàm điều phối sau refactoring

~~~typescript
function reviewOrderAfter(
  lines: readonly OrderLine[]
): OrderReview {
  const { accepted, issues } = classifyLines(lines);
  const { subtotalVnd, taxableSubtotalVnd } =
    calculateTotals(accepted);

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages: findInventoryShortages(accepted),
    previewRows: buildPreviewRows(accepted)
  };
}
~~~

Điểm đáng chú ý:

- Tên các bước cho thấy **đường đi của dữ liệu** mà không phải đọc cùng lúc năm loại trạng thái.
- **accepted** được xác định một lần, rồi các bước dùng lại.
- Các hàm nhỏ **không có side effect**, dễ test từng trách nhiệm.
- Hàm điều phối cho thấy **thứ tự logic**: phân loại trước, dùng các dòng hợp lệ cho phần còn lại.
- Tổng hợp vẫn được xử lý bằng một loop, không ép tách mọi phép cộng.
- Tham chiếu tới input chỉ được đọc trong cùng một lời gọi đồng bộ; với nguồn thay đổi theo thời gian, phải xác nhận snapshot.

### 5.6. Những thay đổi nhìn có vẻ nhỏ nhưng làm sai hành vi

| Thay đổi | Hậu quả có thể xảy ra |
| --- | --- |
| Tính subtotal trên **lines** gốc, không phải **accepted**. | Dòng quantity <= 0 có thể làm sai tổng. |
| Chỉ đưa dòng **đủ tồn kho** vào accepted. | Dòng thiếu hàng bị mất khỏi subtotal và preview, trái hợp đồng ví dụ. |
| Dùng **filter(...).sort(...)** trước dựng preview. | Thứ tự dòng đầu ra thay đổi; **sort** còn mutate mảng được gọi. |
| Dùng một **Set** theo sku mà không có yêu cầu gộp. | Có thể mất dòng trùng SKU và thứ tự gốc. |
| Tính tổng bằng một cấu trúc map keyed theo SKU. | Những dòng có SKU trùng có thể bị ghi đè. |
| Chuyển sang kết quả không giữ **issues** theo thứ tự phát hiện. | UI/test có thể hiển thị thứ tự cảnh báo khác. |
| Thay **quantity <= 0** bằng một điều kiện chặt hơn trong cùng bước. | Có thể thay tập input được chấp nhận; đây là thay đổi yêu cầu, không thuần refactoring. |

## 6. Kiểm thử hành vi trước và sau

Một refactor tốt không chỉ “biên dịch được”; nó cần **chứng minh hai phiên bản trả kết quả như yêu cầu với cùng input hợp lệ**.

### 6.1. Regression test của ví dụ xuyên suốt

~~~typescript
// Jest/Vitest; các kiểu và hàm đã định nghĩa ở mục 4–5.
describe("reviewOrder split-loop refactoring", () => {
  const lines: readonly OrderLine[] = [
    {
      sku: "BOOK-A",
      quantity: 2,
      unitPriceVnd: 100_000,
      inventoryAvailable: 5,
      taxable: true
    },
    {
      sku: "VIDEO-B",
      quantity: 3,
      unitPriceVnd: 50_000,
      inventoryAvailable: 1,
      taxable: false
    },
    {
      sku: "BOOK-C",
      quantity: 0,
      unitPriceVnd: 70_000,
      inventoryAvailable: 7,
      taxable: true
    }
  ];

  const expected: OrderReview = {
    subtotalVnd: 350_000,
    taxableSubtotalVnd: 200_000,
    issues: [
      { sku: "BOOK-C", reason: "NON_POSITIVE_QUANTITY" }
    ],
    shortages: [
      { sku: "VIDEO-B", missingUnits: 2 }
    ],
    previewRows: [
      { sku: "BOOK-A", quantity: 2, lineTotalVnd: 200_000 },
      { sku: "VIDEO-B", quantity: 3, lineTotalVnd: 150_000 }
    ]
  };

  it("preserves the expected review result", () => {
    expect(reviewOrderBefore(lines)).toEqual(expected);
    expect(reviewOrderAfter(lines)).toEqual(expected);
  });

  it("keeps empty-input behavior", () => {
    const empty: OrderReview = {
      subtotalVnd: 0,
      taxableSubtotalVnd: 0,
      issues: [],
      shortages: [],
      previewRows: []
    };

    expect(reviewOrderBefore([])).toEqual(empty);
    expect(reviewOrderAfter([])).toEqual(empty);
  });

  it("reports multiple invalid lines in input order", () => {
    const invalid: readonly OrderLine[] = [
      {
        sku: "A", quantity: -1, unitPriceVnd: 10_000,
        inventoryAvailable: 0, taxable: false
      },
      {
        sku: "B", quantity: 0, unitPriceVnd: 30_000,
        inventoryAvailable: 1, taxable: true
      }
    ];
    const before = reviewOrderBefore(invalid);
    const after = reviewOrderAfter(invalid);

    expect(after).toEqual(before);
    expect(after.issues.map(issue => issue.sku)).toEqual(["A", "B"]);
    expect(after.previewRows).toEqual([]);
    expect(after.subtotalVnd).toBe(0);
  });

  it("does not mutate the input lines", () => {
    const input = lines.map(line => ({ ...line }));
    const snapshot = input.map(line => ({ ...line }));

    reviewOrderAfter(input);

    expect(input).toEqual(snapshot);
  });
});
~~~

Những test này bảo vệ các kết quả **được đặc tả**. Chỉ viết **expect(after).toEqual(before)** có thể khiến hai phiên bản cùng sai mà vẫn xanh, nên phải có **expected result độc lập**.

### 6.2. Các test nên thêm theo hợp đồng thật

| Trường hợp | Câu hỏi cần kiểm tra |
| --- | --- |
| **Không có dòng** | Các tổng bằng 0, danh sách kết quả rỗng? |
| **Tất cả dòng không hợp lệ** | Có issue đầy đủ và không tạo subtotal/preview? |
| **Dòng cuối cùng sai** | Các dòng trước còn được xử lý theo contract không? |
| **Thiếu tồn kho** | Dòng đó có vẫn tính vào subtotal và preview như đã quy định? |
| **Hai dòng cùng SKU** | Có giữ cả hai hay cần gộp theo yêu cầu? |
| **Thứ tự dòng** | Preview và issue có giữ thứ tự xuất hiện? |
| **Giá trị 0** | Có bị bỏ qua do phép **||** hoặc điều kiện truthy không? |
| **Số lớn và làm tròn** | Có vượt **Number.MAX_SAFE_INTEGER** hoặc cần đơn vị tiền tệ chính xác hơn không? |
| **Input bị sửa ngoài ý muốn** | Có thao tác **sort/reverse/splice** gây đổi collection gốc? |
| **Dữ liệu lồng** | Snapshot có cần clone sâu hoặc chuyển thành value object không? |

Không phải mọi test trong bảng đều cần cho một hàm thực tế. Chọn theo **ngữ cảnh, tác động của lỗi và hợp đồng đầu vào**.

## 7. Giữ một lượt duyệt nhưng đặt tên cho các thao tác

Trong một số trường hợp, việc **chia thành nhiều lượt** không phù hợp:

- Input là một stream không tua lại được.
- Phải thực hiện hành động **theo thứ tự từng phần tử**.
- Bộ nhớ không cho phép lưu các collection trung gian.
- Nhiều bước phụ thuộc vào kết quả vừa tính của **chính item hiện tại**.
- Phân tích hiệu năng cho thấy nhiều lượt duyệt làm tăng chi phí đáng kể.

Khi đó, tách **mục đích của code** không nhất thiết phải tách **lượt duyệt**.

~~~typescript
type LineDecision = Readonly<{
  issue: LineIssue | null;
  lineTotalVnd: number | null;
  shortage: InventoryShortage | null;
  previewRow: PreviewRow | null;
}>;

function evaluateLine(line: OrderLine): LineDecision {
  if (line.quantity <= 0) {
    return {
      issue: {
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      },
      lineTotalVnd: null,
      shortage: null,
      previewRow: null
    };
  }

  const lineTotalVnd = line.unitPriceVnd * line.quantity;
  return {
    issue: null,
    lineTotalVnd,
    shortage: line.inventoryAvailable < line.quantity
      ? {
          sku: line.sku,
          missingUnits: line.quantity - line.inventoryAvailable
        }
      : null,
    previewRow: {
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    }
  };
}
~~~

Sau đó, vòng lặp chính vẫn thực hiện **một lượt** và tích lũy dữ liệu nhận được:

~~~typescript
function reviewOrderOnePass(
  lines: readonly OrderLine[]
): OrderReview {
  const issues: LineIssue[] = [];
  const shortages: InventoryShortage[] = [];
  const previewRows: PreviewRow[] = [];
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of lines) {
    const decision = evaluateLine(line);

    if (decision.issue !== null) {
      issues.push(decision.issue);
      continue;
    }

    // Theo hợp đồng evaluateLine, nhánh không có issue
    // luôn trả lineTotalVnd và previewRow hợp lệ.
    if (decision.lineTotalVnd === null ||
        decision.previewRow === null) {
      throw new Error("Invalid line decision");
    }

    subtotalVnd += decision.lineTotalVnd;
    if (line.taxable) {
      taxableSubtotalVnd += decision.lineTotalVnd;
    }
    if (decision.shortage !== null) {
      shortages.push(decision.shortage);
    }
    previewRows.push(decision.previewRow);
  }

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages,
    previewRows
  };
}
~~~

**Đánh đổi:** Một lượt duyệt giữ thứ tự dữ liệu, không tạo mảng accepted, nhưng kiểu **LineDecision** có nhiều trường nullable và một điều kiện invariant để bảo đảm tính nhất quán. Với bài toán nhỏ, phiên bản **reviewOrderBefore** có thể còn dễ hiểu hơn phương án này. Nó là **một lựa chọn khi có ràng buộc một lượt**, không phải mẫu phải áp dụng cho mọi loop.

Một cách khác là gọi các helper ngắn ngay trong loop, không tạo **LineDecision** lớn:

~~~typescript
for (const line of lines) {
  if (!isAcceptedLine(line)) {
    issues.push(issueFor(line));
    continue;
  }

  addLineToTotals(line, totals);
  addShortageIfAny(line, shortages);
  previewRows.push(previewRowFor(line));
}
~~~

Đây là **phác thảo cấu trúc**; các helper và **totals** cần được định nghĩa theo hợp đồng thực. Nó giữ một lượt nhưng vẫn có thể làm rõ tên từng trách nhiệm. Tuy nhiên, helper **addLineToTotals** có side effect lên **totals**: người dùng API phải biết điều đó; trong nhiều trường hợp một hàm trả về giá trị rồi tổng hợp rõ ràng sẽ dễ kiểm tra hơn.

### 7.1. Đừng tách thành quá nhiều hàm ủy quyền vô nghĩa

Những tên như **processLineStep1**, **processLineStep2** và **processLineStep3** không diễn đạt ý nghĩa. Nếu muốn hiểu một phép tính chỉ ba dòng mà phải mở năm file, refactor có thể đã tạo **Middle Man** hoặc **Speculative Generality**.

Mức tách tốt là mức mỗi hàm có **trách nhiệm diễn đạt được**, một hợp đồng đầu vào/đầu ra rõ và giúp xem xét thay đổi riêng lẻ.

## 8. Pipeline **filter/map/reduce**: rõ hơn ở đâu, rủi ro ở đâu?

Các hàm xử lý collection cho phép diễn đạt các bước theo ngôn ngữ gần với **mục đích**:

~~~typescript
const acceptedLines = lines.filter(line => line.quantity > 0);

const previewRows = acceptedLines.map(line => ({
  sku: line.sku,
  quantity: line.quantity,
  lineTotalVnd: line.unitPriceVnd * line.quantity
}));

const subtotalVnd = previewRows.reduce(
  (sum, row) => sum + row.lineTotalVnd,
  0
);
~~~

Ở đây người đọc thấy một pipeline **chọn → biến đổi → cộng tổng**. Tuy nhiên, muốn có đầy đủ **issues**, **shortages** và **taxableSubtotalVnd**, phải bổ sung những bước có hợp đồng rõ, không chỉ thay từng lệnh **for** bằng một tổ hợp ngắn hơn.

### 8.1. Không nhất thiết mọi bước cần một mảng trung gian

- **filter** và **map** của Array tạo mảng mới.
- **reduce** có thể gộp kết quả mà không tạo mảng kết quả mới, nhưng accumulator phức tạp có thể trở thành **God Accumulator**.
- **some/every/find** có thể dừng sớm; thay bằng **filter** rồi kiểm tra độ dài có thể mất đặc tính này.
- **for...of** thường dễ hiểu hơn nếu có nhiều nhánh, lỗi hoặc side effect có chủ ý.
- Với **generator/iterator**, việc duyệt có thể tiêu thụ nguồn; một pipeline lazy không giống Array nhiều lượt duyệt.

**Chọn cú pháp giúp diễn đạt ý định**, không chạy theo sở thích “functional luôn tốt hơn imperative” hoặc ngược lại.

### 8.2. Mùi mới: một **reduce** làm tất cả

~~~typescript
const result = lines.reduce((acc, line) => {
  if (line.quantity <= 0) {
    acc.issues.push({ sku: line.sku, reason: "NON_POSITIVE_QUANTITY" });
    return acc;
  }
  const amount = line.quantity * line.unitPriceVnd;
  acc.subtotalVnd += amount;
  if (line.taxable) acc.taxableSubtotalVnd += amount;
  if (line.inventoryAvailable < line.quantity) {
    acc.shortages.push({
      sku: line.sku,
      missingUnits: line.quantity - line.inventoryAvailable
    });
  }
  acc.previewRows.push({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: amount
  });
  return acc;
}, initialReview);
~~~

Đây chỉ là **đổi hình thức** của vòng lặp ban đầu: accumulator có nhiều state và vẫn trộn mọi trách nhiệm. **reduce** không tự giải quyết Confusing Loops; thậm chí nếu cần biết cấu trúc **initialReview** từ nơi xa, việc đọc có thể khó hơn.

### 8.3. Một pipeline tốt có thể chia sẻ dữ liệu trung gian

Trong ví dụ, nếu preview đã có **lineTotalVnd**, một phép tổng từ previewRows có thể tránh tính lại thành tiền. Nhưng **taxableSubtotalVnd** cần biết **taxable**; nếu preview row không có thông tin này, đừng mở rộng DTO của UI chỉ để tiện tính toán nghiệp vụ.

**Tối ưu tái sử dụng dữ liệu không được làm lệch ranh giới trách nhiệm.** Có thể giữ một helper thuần **lineTotalVnd(line)** và gọi ở hai bước, hoặc giữ tổng từ bước tính riêng nếu dễ hiểu hơn.

## 9. Điều kiện dừng sớm thay đổi ngữ nghĩa

Một lượt duyệt có **break**, **return**, **some**, **every** hoặc **find** có thể dừng khi đủ thông tin. Khi tách thành nhiều lượt hoặc xử lý hết trước rồi trả kết quả, thứ tự và lượng công việc sẽ đổi.

~~~typescript
function firstInvalidSku(
  lines: readonly OrderLine[]
): string | null {
  for (const line of lines) {
    if (line.quantity <= 0) return line.sku;
  }
  return null;
}
~~~

Hàm trả về **SKU không hợp lệ đầu tiên**; nó không tạo danh sách tất cả lỗi. Thay bằng:

~~~typescript
function allInvalidSkus(
  lines: readonly OrderLine[]
): readonly string[] {
  return lines
    .filter(line => line.quantity <= 0)
    .map(line => line.sku);
}
~~~

đã thay hợp đồng từ **tìm đầu tiên** sang **thu thập tất cả**, có thể tăng chi phí và thay thời điểm phát hiện lỗi. Dù caller lấy **allInvalidSkus(lines)[0]**, các phần tử sau vẫn đã được kiểm tra.

### 9.1. Dừng sớm có thể rất quan trọng

- Một truy vấn **tìm item đầu tiên** không cần đọc hàng triệu phần tử còn lại.
- Validation có thể yêu cầu **trả lỗi đầu tiên** vì chính sách ưu tiên.
- Đọc stream có thể tốn I/O theo mỗi phần tử.
- Trong thuật toán tìm kiếm, điều kiện dừng là một phần **bất biến và độ phức tạp thực tế**.

Nếu yêu cầu mới cần liệt kê **tất cả lỗi**, đó là **thay đổi hành vi có chủ đích**, không chỉ refactoring.

### 9.2. Một **continue** có thể áp dụng cho nhiều bước, nhưng không phải tất cả

Trong ví dụ đơn hàng, **quantity <= 0** làm dòng bị loại khỏi tất cả kết quả ngoại trừ **issues**. Nếu có yêu cầu mới vẫn hiển thị dòng sai trong preview để người dùng sửa, ta không thể tiếp tục dùng chung tập **accepted** cho preview. Lúc đó **đường dữ liệu đầu vào khác nhau** cho mỗi bước và việc tách có thể giúp phát hiện sự khác biệt này rõ hơn.

Đừng cố tái sử dụng một bộ lọc cho mọi bước chỉ vì vòng lặp cũ có một **continue**. Hãy đối chiếu **quy tắc được xác nhận của từng kết quả**.

## 10. Thứ tự tác dụng phụ: lý do quan trọng để **không** tách thành nhiều lượt

Xét một lô giao dịch:

~~~typescript
async function processBefore(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await repository.save(request);
    await notifier.sendReceipt(request.id);
  }
}
~~~

Hợp đồng hiện tại có thể là **lưu từng request rồi mới gửi biên nhận của chính request đó**. Một refactor nhìn có vẻ tách trách nhiệm:

~~~typescript
async function processAfterNaive(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await repository.save(request);
  }
  for (const request of requests) {
    await notifier.sendReceipt(request.id);
  }
}
~~~

**Không tương đương.**

| Sự kiện | Một lượt theo từng item | Hai lượt theo mục đích |
| --- | --- | --- |
| Thứ tự với hai request A, B | save(A) → notify(A) → save(B) → notify(B). | save(A) → save(B) → notify(A) → notify(B). |
| Nếu **save(B)** thất bại | A có thể đã được thông báo. | A chưa được thông báo. |
| Nếu **notify(A)** thất bại | B có thể chưa được lưu. | B đã được lưu. |
| Quan sát bởi hệ thống ngoài | Có thể nhận sự kiện A trước khi B được lưu. | Có thể nhận thông báo sau khi cả hai đã được lưu. |
| Retry | Tập thao tác đã hoàn thành khác nhau. | Cần chính sách retry/idempotency khác. |

Nếu muốn chia **đọc/ghi/notify** thành các **giai đoạn** để có một hợp đồng mới, cần quyết định nghiệp vụ và thiết kế độ tin cậy rõ ràng; với hệ thống thực còn có vấn đề transaction, outbox, idempotency, timeout và lỗi một phần.

### 10.1. Giữ một lượt, trích xuất những thao tác có tên

~~~typescript
async function persistThenNotify(
  request: Request
): Promise<void> {
  await repository.save(request);
  await notifier.sendReceipt(request.id);
}

async function processWithNamedOperation(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await persistThenNotify(request);
  }
}
~~~

Ở đây thứ tự theo từng request được bảo toàn; hàm có tên nêu mục đích **lưu rồi thông báo**. Nhưng hàm này vẫn không tự bảo đảm **atomicity** giữa DB và hệ thống gửi biên nhận. Tên rõ là bước cải thiện khả năng hiểu, không thay thế một thiết kế xử lý lỗi hoàn chỉnh.

### 10.2. “Validation toàn lô trước” cũng có thể đổi hành vi

Giả sử code cũ xử lý từng item:

~~~typescript
for (const item of items) {
  validate(item);
  await save(item);
}
~~~

Đổi thành:

~~~typescript
for (const item of items) validate(item);
for (const item of items) await save(item);
~~~

Nếu item thứ ba sai, code cũ có thể đã lưu hai item đầu; code mới chưa lưu gì. Cách thứ hai **có thể an toàn hơn theo yêu cầu mới**, nhưng đó là thay đổi hợp đồng batch cần được chấp thuận và test — không chỉ “Split Loop”.

## 11. Lỗi, ngoại lệ và thời điểm quan sát

Ngay cả khi không có I/O, việc tách vòng lặp có thể làm thay đổi **thứ tự phát sinh exception**.

~~~typescript
function transformAndCheck(items: readonly Item[]): Result[] {
  const results: Result[] = [];
  for (const item of items) {
    const normalized = normalize(item); // Có thể throw.
    checkBusinessRule(normalized);      // Có thể throw.
    results.push(project(normalized));  // Có thể throw.
  }
  return results;
}
~~~

Nếu chuyển thành **normalize tất cả → check tất cả → project tất cả**, khi item A bị lỗi **checkBusinessRule** còn item B bị lỗi **normalize**, lỗi quan sát đầu tiên có thể đổi. Trong phiên bản theo từng item, **check(A)** chạy trước **normalize(B)**; trong phiên bản nhiều lượt, **normalize(B)** chạy trước **check(A)**.

### 11.1. Checklist về lỗi khi thay thứ tự

Trước khi đổi từ một lượt sang nhiều lượt, hãy hỏi:

1. Mỗi bước có thể **throw** hoặc trả lỗi không?
2. Lỗi nào có **độ ưu tiên** theo nghiệp vụ?
3. Caller có phụ thuộc vào **lỗi đầu tiên** hoặc chuỗi lỗi có thứ tự không?
4. Có log, metric, audit hoặc callback được thực hiện trước lỗi không?
5. Có làm lộ **thông tin nhạy cảm** qua thay đổi thứ tự xác thực hay không?
6. Có cleanup hoặc **finally** cần chạy sau khi xử lý từng item không?

Không nên tạo hàng loạt bước thuần riêng nếu điều đó khiến một đường lỗi quan trọng phải đọc xuyên rất nhiều module. Tên và cấu trúc cần giúp suy luận **đường thành công và đường thất bại**.

### 11.2. Với phép toán số, thứ tự cộng cũng có thể ảnh hưởng

Số thực dấu phẩy động không phải số học chính xác tuyệt đối. Nếu tách bước và vô tình **sort** dữ liệu hoặc gom nhóm rồi cộng theo thứ tự mới, kết quả có thể hơi khác do thứ tự làm tròn. Với số tiền, còn phải tuân theo **đơn vị, giới hạn an toàn và chính sách làm tròn**.

Trong ví dụ ta giả định số nguyên VND nằm trong phạm vi an toàn, và các phép cộng giữ thứ tự dòng; ngoài giả định đó, cần thêm test cho số lớn và cách tính tiền đúng kiểu dữ liệu.

## 12. Multi-pass, bộ nhớ và hiệu năng: cân bằng đúng

Tách thành nhiều lượt duyệt không tự làm thuật toán sai về độ phức tạp tiệm cận. Ví dụ, với **n** dòng:

- Một vòng lặp tuyến tính: khoảng **n** lần xử lý.
- Bốn vòng lặp tuyến tính: khoảng **4n** lần xử lý, vẫn là **O(n)** khi số lượt cố định.
- Tạo **accepted** và các collection kết quả cần thêm bộ nhớ, thường có thể tới **O(n)** tùy số phần tử và shape đầu ra.

Tuy nhiên, **Big-O không cho biết chi phí thực tế**. Với dữ liệu lớn, nhiều lượt duyệt có thể tăng số lần đọc bộ nhớ, allocation, pressure lên garbage collector và làm giảm locality. Ngược lại, các bước nhỏ có thể dễ tối ưu riêng hoặc dùng lại ở những luồng khác.

### 12.1. Bảng đánh đổi

| Khía cạnh | Một lượt nhiều nhiệm vụ | Nhiều lượt theo mục đích |
| --- | --- | --- |
| **Khả năng hiểu từng trách nhiệm** | Có thể kém khi nhiều nhánh/biến. | Thường tốt hơn nếu các bước độc lập và có tên. |
| **Số lần duyệt** | Ít, phù hợp streaming và dữ liệu lớn. | Nhiều hơn, có chi phí hằng số và đọc lại. |
| **Collection trung gian** | Có thể không cần thêm input collection. | Có thể cần accepted/normalized và mảng đầu ra. |
| **Tính độc lập của test** | Test phải dựng kết quả nhiều mục đích một lúc. | Có thể test riêng validation, aggregation, projection. |
| **Thứ tự side effect** | Theo từng phần tử, dễ giữ local sequence. | Có thể đổi sang xử lý theo giai đoạn, cần xác nhận. |
| **Khả năng dừng sớm** | Dễ dùng return/break. | Có thể phải đọc nhiều hơn nếu tách không phù hợp. |
| **Input chỉ đọc một lần** | Phù hợp với iterator/stream. | Có thể không khả thi nếu không buffer. |
| **Thay đổi một chính sách** | Có thể chạm các nhánh cùng loop. | Có thể cục bộ hơn nếu trách nhiệm phân định đúng. |

### 12.2. Khi nào cần đo?

Nếu loop xử lý **vài chục phần tử** trong một use case UI, lợi ích rõ ràng về khả năng hiểu thường đáng cân nhắc hơn tối ưu quá sớm. Nếu nó xử lý **hàng triệu bản ghi**, nằm trên hot path hoặc có giới hạn latency/bộ nhớ, phải benchmark theo **workload đại diện** trước khi chấp nhận thêm lượt duyệt.

Không nên tuyên bố “tách loop chắc chắn chậm hơn gấp bốn” hay “compiler tự tối ưu hết”: kết quả còn phụ thuộc runtime, dữ liệu, allocation, cache, GC và công việc mỗi bước.

### 12.3. Tránh biến một lượt thành **O(n²)** do tìm kiếm lồng

~~~typescript
// Với n dòng, một phép find trên toàn bộ collection cho mỗi dòng
// có thể gây chi phí bậc hai.
for (const line of lines) {
  const matchingStock = stockRows.find(row => row.sku === line.sku);
  // ...
}
~~~

Nếu **stockRows** có kích thước cùng bậc với **lines**, repeated **find** có thể lên **O(n²)**. Một bước xây **Map<sku, stock>** rồi tra cứu khi xử lý từng dòng có thể cải thiện độ phức tạp trong tình huống dữ liệu phù hợp. Tuy nhiên, phải xác định cách xử lý **SKU trùng**, thứ tự và trường hợp không tìm thấy; không đổi semantics chỉ để tối ưu.

**Tách bước cũng có thể cải thiện hiệu năng** khi giúp nhận ra một phép tìm kiếm lặp có thể được tiền xử lý.

## 13. Stream, generator và nguồn không thể duyệt lại

Đây là một phản ví dụ quan trọng với “Split Loop” máy móc.

~~~typescript
function* readThreeLines(): Generator<number> {
  yield 10;
  yield 20;
  yield 30;
}

const source = readThreeLines();

let sum = 0;
for (const value of source) {
  sum += value;
}

let count = 0;
for (const value of source) {
  count += 1;
}

// sum = 60, nhưng count = 0: generator đã bị tiêu thụ.
~~~

Với generator/iterator, lần duyệt đầu có thể tiêu thụ toàn bộ giá trị. Dùng nhiều loop trên **cùng một iterator** không giống nhiều loop trên **một mảng**.

### 13.1. Ba hướng lựa chọn

1. **Một lượt, các helper có tên:** giữ nguồn stream và tính nhiều kết quả qua một reducer/collector rõ ràng.
2. **Buffer dữ liệu đủ nhỏ:** chuyển iterator thành collection trước, rồi xử lý theo nhiều bước; phải chấp nhận bộ nhớ và thời điểm tải.
3. **Pipeline streaming/lazy:** tổ chức các bước theo transform/filter có thể xử lý từng item; phải hiểu cách stream được điều phối, lỗi và backpressure.

Với file/network stream, còn có:

- Backpressure và tốc độ nguồn/đích.
- Lỗi hoặc ngắt kết nối giữa chừng.
- Đảm bảo cleanup.
- Việc dữ liệu nguồn thay đổi nếu mở lại truy vấn.
- Thứ tự bản ghi, replay và khả năng retry.

Đừng áp **array.filter/map** cho nguồn rất lớn mà không kiểm tra chi phí materialize toàn bộ.

### 13.2. Dữ liệu đọc lại có thể **không giống lần đầu**

Một collection trong RAM bất biến trong một lời gọi có thể được duyệt lại an toàn. Nhưng nếu mỗi lượt duyệt là **một truy vấn database mới** hoặc đọc một API phân trang, dữ liệu có thể thay đổi giữa hai lượt. Khi đó, tổng và danh sách có thể đến từ **hai snapshot khác nhau**.

Hãy phân biệt:

- **Tách hai lượt trên cùng một snapshot đáng tin**;
- **Thực hiện hai lần đọc từ nguồn mutable ngoài hệ thống**.

Nếu cần nhất quán, có thể cần transaction với mức isolation phù hợp, snapshot/version hoặc tải dữ liệu vào một tập ổn định trước. Đó là yêu cầu về **consistency**, không chỉ cấu trúc loop.

## 14. Thao tác bất đồng bộ và concurrency

Đổi vị trí **await** hoặc chuyển từ tuần tự sang song song không phải refactoring thuần túy.

### 14.1. Hai cách xử lý có contract khác

~~~typescript
// Tuần tự: tác vụ sau bắt đầu khi tác vụ trước kết thúc.
for (const item of items) {
  await sendToProvider(item);
}

// Song song: các tác vụ có thể chạy xen kẽ;
// thời điểm hoàn tất và lỗi có thể khác.
await Promise.all(items.map(item => sendToProvider(item)));
~~~

**Promise.all** không bảo đảm side effect hoàn tất theo thứ tự input; nó trả kết quả theo thứ tự input khi tất cả thành công, nhưng các tác vụ có thể đang xử lý đồng thời. Nếu một promise reject, những tác vụ đã bắt đầu không tự bị hủy. Với provider có rate limit, retry hoặc idempotency, hai cách có thể khác đáng kể.

Nếu mục tiêu của bài là **làm rõ mục đích**, không nên tự đổi sang parallelism trong cùng bước. Thay đổi concurrency cần test và review riêng.

### 14.2. Mutation trước/sau **await** cần được theo dõi

~~~typescript
for (const order of orders) {
  const quote = calculateQuote(order);
  await saveQuote(order.id, quote);
  order.status = "QUOTED";
}
~~~

Nếu **order** được chia sẻ với consumer khác, nó có thể bị sửa trong thời gian **await**; kết quả lưu và trạng thái sau đó không còn đồng bộ. Tách phép tính ra trước tất cả lần lưu có thể làm khác thời điểm quan sát state.

Giải pháp có thể cần **snapshot**, ownership hoặc transaction/versioning ở storage, không chỉ tách loop. Đây là nơi Confusing Loops giao với **Mutable Data** và **Global Data**.

## 15. Chọn kỹ thuật refactoring theo triệu chứng

| Dấu hiệu có bằng chứng | Kỹ thuật cân nhắc | Giá trị | Điều cần tránh |
| --- | --- | --- | --- |
| Một lượt duyệt làm nhiều việc **độc lập**, dữ liệu duyệt lại được. | **Split Loop**. | Mỗi bước có đầu vào/đầu ra và tên rõ. | Đổi thứ tự tác dụng phụ hoặc lỗi. |
| Cần giữ một lượt theo item. | **Extract Function**, đặt tên helper/operation. | Rõ trách nhiệm mà giữ thứ tự. | Tạo nhiều pass-through functions không thêm ý nghĩa. |
| Các bước là **lọc → biến đổi → tổng hợp** thuần. | **Replace Loop with Pipeline**. | Diễn đạt dòng dữ liệu gọn và dễ test. | Một reduce khổng lồ; mảng trung gian gây áp lực bộ nhớ. |
| Một biến tạm bị gán lại với nhiều ý nghĩa. | **Split Temporary Variable**, **Introduce Explaining Variable**. | Đọc rõ vai trò của giá trị ở từng bước. | Tách loop khi chỉ cần đổi tên hai biến. |
| Vòng lặp vừa **query** vừa làm **mutation** ngầm. | **Separate Query from Modifier** khi contract cho phép. | Caller biết khi nào có side effect. | Tách read–write cần nguyên tử thành hai lời gọi độc lập. |
| Nhiều nơi cùng phân nhánh theo mode/status. | **Extract Policy/Move Method** khi là cùng một quyết định. | Giảm Duplicate Code/Repeated Switches. | Gom các chính sách độc lập thành God Policy. |
| Các bước cần giữ một invariant hoặc state machine. | Giữ một loop có cấu trúc hoặc tách các trạng thái có tên. | Bảo vệ luật thứ tự. | Tách pass làm mất invariant. |
| Xử lý tập rất lớn/stream. | Một-pass collector hoặc streaming pipeline. | Giảm materialization và số lần đọc. | Duyệt lại iterator đã tiêu thụ hoặc tải tất cả vào RAM. |
| Có side effect DB/HTTP/event. | Tách logic thuần khỏi I/O, giữ orchestration rõ. | Dễ test quyết định mà vẫn bảo vệ transaction. | Tự chuyển I/O sang các pass khác thứ tự. |

**Tên kỹ thuật không phải quyết định cuối.** Phải nêu vì sao nó giải quyết đúng khó khăn mà code hiện tại gây ra.

## 16. Liên hệ với những code smell khác

| Code smell | Điểm giao với vòng lặp khó hiểu | Điều cần phân biệt |
| --- | --- | --- |
| **Long Method** | Nhiều mục đích trộn trong một loop khiến method dài và khó đọc. | Một thuật toán dài nhưng thống nhất có thể cần giữ một loop. |
| **Large Class** | Class điều phối validation, báo giá, lưu DB và thông báo trong một method/loop. | Tách loop không thay thế việc phân định trách nhiệm của class. |
| **Duplicate Code** | Nhiều loop ở nhiều nơi cùng tính một policy hoặc lọc theo cùng hợp đồng. | Đoạn lọc giống cú pháp có thể khác chính sách nghiệp vụ. |
| **Feature Envy** | Loop đọc/sửa sâu trạng thái object khác để tự quyết định hành vi. | Đọc DTO để dựng báo cáo không tự chứng minh envy. |
| **Shotgun Surgery** | Thay điều kiện hợp lệ buộc sửa nhiều loop/bộ lọc sao chép. | Nhiều consumer dùng kết quả đã tính không phải cùng quyết định bị sao chép. |
| **Mutable Data** | Loop sửa input hoặc shared accumulator qua alias, gây hành vi theo thời điểm. | Biến tích lũy cục bộ trong một loop thường hợp lý. |
| **Global Data** | Loop phụ thuộc trạng thái module/singleton thay đổi giữa các lượt. | Loop thuần nhận input tường minh có thể duyệt nhiều pass an toàn. |
| **Repeated Switches** | Nhiều nhánh phân loại theo mode/status nằm trong loop ở nhiều nơi. | Tập trung cùng quyết định không có nghĩa xóa mọi switch. |
| **Speculative Generality** | Một loop được thay bằng engine/registry/strategy cho những bước chưa có biến thể. | Tách vài hàm thuần có tên thường đủ cho trường hợp đang có. |

### 16.1. Không biến việc tách loop thành việc chia vụn class

Nếu ban đầu có một hàm báo cáo, đừng mặc định cần **ValidationStrategyRegistry**, **AggregationEngine**, **ProjectionFactory** và một container DI chỉ để xử lý bốn bước cố định.

Một vài hàm thuần trong cùng module có thể giúp người đọc tách mục đích mà không thêm nhiều lớp. Khi xuất hiện **ràng buộc thay thế thật**, dependency I/O hoặc trách nhiệm độc lập, mới cân nhắc class/interface thích hợp.

### 16.2. Không dùng Split Loop để né một vấn đề quyền sở hữu

Nếu ba service cùng sửa **order.totalVnd** ngoài ý muốn, việc tách một loop thành ba pass có thể làm tăng số chỗ sửa. Cần xác định **ai sở hữu tổng**, có nên tính khi đọc hay cập nhật qua một API có bất biến. Trọng tâm ở đây là **Mutable Data**, không phải số vòng.

## 17. Quy trình refactoring có kiểm chứng

### Bước 1 — Nêu triệu chứng bằng thay đổi thật

Ghi cụ thể: “Mỗi lần sửa quy tắc quantity hợp lệ, phải hiểu lại subtotal, thiếu tồn kho và preview trong một loop.” Hoặc: “Vòng lặp vừa lưu DB vừa gửi event nên rất khó test đường lỗi.” Tránh nói “loop dài quá nên xấu”.

### Bước 2 — Xác định hợp đồng và kết quả

Ghi input, output, thứ tự kết quả, điều kiện bỏ qua, cách dừng sớm, lỗi, side effect và quy tắc số học. Nếu có nguồn stream hoặc database, xác định nó có thể duyệt lại và có snapshot ổn định không.

### Bước 3 — Gắn nhãn từng phần trong loop

Tìm đoạn **validate/filter**, **aggregate**, **transform**, **search**, **mutate**, **call I/O**. Nối mỗi đoạn với biến nó đọc/ghi. Một đoạn có thể phục vụ nhiều kết quả cùng một mục đích; không cần ép mỗi biến thành một bước.

### Bước 4 — Kiểm tra phụ thuộc giữa các bước

Hỏi:

- Bước B có cần kết quả từ A **cho cùng item** không?
- Nếu làm A trên tất cả item trước B, có đổi hành vi không?
- Lỗi nào được phát hiện trước?
- Có thay đổi trạng thái nguồn hoặc phụ thuộc vào giá trị đọc tại từng thời điểm không?
- Có thứ tự side effect hoặc transaction cần giữ không?

Nếu câu trả lời chưa rõ, **chưa vội Split Loop**.

### Bước 5 — Đặt test characterization và expected result

Từ hợp đồng, viết test input rỗng, item hợp lệ, không hợp lệ, thứ tự, nhiều lỗi, dữ liệu biên và những đường side effect quan trọng. So sánh trước/sau với expected result riêng, không chỉ so hai implementation.

### Bước 6 — Chọn thay đổi nhỏ nhất

Đổi tên biến trước nếu đủ. Nếu vẫn khó hiểu, trích xuất helper có tên trong cùng loop. Khi các bước độc lập và input có thể duyệt lại, tách thành những pass rõ. Đừng thêm framework không phục vụ use case đang có.

### Bước 7 — Di chuyển từng bước và kiểm thử lại

Giữ nguyên bộ lọc, thứ tự kết quả và các nhánh dừng. Với code có tác dụng phụ, không tự đổi từ xử lý **per-item** sang **per-stage**. Chia thành các PR nhỏ nếu cần để dễ cô lập lỗi.

### Bước 8 — Đo lại hiệu năng và độ dễ hiểu

Với hot path, benchmark workload đại diện và đo allocation/bộ nhớ. Với code nghiệp vụ thường, thử một yêu cầu thay đổi cụ thể: developer có nhận ra đúng hàm cần sửa, hiểu tác động và chạy test mục tiêu không?

### Bước 9 — Xem lại ranh giới và chống overengineering

Sau refactor, nếu người đọc phải qua sáu class và năm adapter để tính subtotal, có thể đã tách quá mức. Nếu nhiều helper vẫn sửa cùng accumulator hoặc phụ thuộc global, nguyên nhân chưa được giải quyết. Thiết kế tốt nên có **luồng dữ liệu rõ và ít quyết định ngầm hơn**.

## 18. Các tình huống phân biệt trong code review

### Tình huống A — Lọc và tổng hợp lẫn nhau

Một loop loại order line thiếu quantity, cộng subtotal và dựng preview.

**Chẩn đoán:** Có ứng viên tách **phân loại → tổng hợp → preview** nếu input là collection thuần, có thể duyệt lại và các bước độc lập. Bảo vệ hành vi của dòng bị loại và thứ tự preview. Ví dụ chính của bài minh họa hướng này.

### Tình huống B — Một thuật toán duyệt đồ thị

Một vòng **DFS** vừa đánh dấu visited, đẩy stack và cập nhật cha của node; có nhiều điều kiện.

**Chẩn đoán:** Các thao tác là một **bất biến thuật toán**. Tách thành “đánh dấu tất cả node → duyệt tất cả node” sẽ sai. Cần tên tốt, comment invariant và test đồ thị có chu trình hơn là cố chia thành nhiều lượt.

### Tình huống C — Loop kiểm tra tồn kho rồi giữ chỗ

Vòng lặp đi qua đơn hàng, kiểm tra kho rồi giảm tồn sau mỗi item. Có đề xuất “kiểm tra hết rồi trừ hết”.

**Chẩn đoán:** Đây là vấn đề **atomicity/transaction và concurrency**. Nếu hợp đồng là all-or-nothing, chuyển thành hai giai đoạn có thể hợp lý **khi có transaction bảo vệ dữ liệu**; nếu không, tồn kho có thể đổi giữa kiểm tra và ghi. Không tự coi là refactoring bảo toàn hành vi.

### Tình huống D — Vòng lặp gửi email và ghi lịch sử

Mỗi lần gửi email thành công mới ghi trạng thái đã gửi. Đề xuất lưu tất cả trạng thái trước rồi gửi email toàn bộ.

**Chẩn đoán:** Thay đổi thứ tự side effect và cách xử lý lỗi. Cần giữ một lượt theo item hoặc thiết kế workflow/outbox rõ với contract mới và test failure. Không Split Loop máy móc.

### Tình huống E — Hai thống kê trong một pass

Một loop tính **min** và **max** của một triệu số trong bộ nhớ, không ghi ra ngoài.

**Chẩn đoán:** Hai thống kê phục vụ cùng một mục đích **mô tả khoảng giá trị** và có thể tính trong một lượt với accumulator nhỏ. Tách hai pass chưa chắc cải thiện khả năng đọc; nếu cần dùng riêng min/max hoặc test riêng, tách helper có thể cân nhắc.

### Tình huống F — Chuỗi **filter/map/reduce** có quá nhiều pass

Code filter một triệu bản ghi thành mảng, map thêm một mảng, rồi reduce, dù chỉ cần tổng một con số.

**Chẩn đoán:** Pipeline nhìn rõ nhưng có thể tốn allocation. Nếu đây là hot path được đo, một-pass accumulator đặt tên tốt có thể phù hợp hơn. Không tuyên bố tối ưu nếu chưa có số đo.

### Tình huống G — Generator chỉ được duyệt một lần

Một hàm đọc file thành generator, lượt đầu tìm lỗi; lượt hai định tổng số bản ghi. Lượt hai nhận 0.

**Chẩn đoán:** Nguồn bị tiêu thụ. Dùng single-pass collector, buffer có kiểm soát hoặc mở nguồn mới với snapshot/consistency thích hợp. Đây không chỉ là vấn đề style.

### Tình huống H — Cùng một validation bị sao chép vào nhiều pass

Sau refactor, **calculateSubtotal**, **buildPreview** và **findShortage** đều viết **if (quantity <= 0) continue**, nhưng sau đó một hàm dùng điều kiện **< 0**.

**Chẩn đoán:** Tách sai ranh giới, làm lặp một chính sách. Một bước **classifyLines** hoặc hàm predicate có tên và contract được kiểm chứng có thể giảm lệch. Nếu mỗi bước có chính sách khác nhau, không ép dùng cùng bộ lọc.

### Tình huống I — Dựng báo cáo làm thay đổi dữ liệu gốc

Loop báo cáo gọi **items.sort(...)** trước khi dựng preview, khiến giao diện giỏ cũng đổi thứ tự.

**Chẩn đoán:** **sort** mutate mảng gốc; có thể tạo bản copy, dùng phép sắp xếp không mutate nếu runtime hỗ trợ và test thứ tự. Đây là vấn đề ownership/Mutable Data, dù có một hay nhiều vòng.

### Tình huống J — Validation có thứ tự ưu tiên

Một form trả về **lỗi đầu tiên** theo thứ tự: quyền → dữ liệu → quota. Nhóm tách thành ba vòng trên các trường và trả toàn bộ lỗi.

**Chẩn đoán:** Đã đổi hành vi ưu tiên và nội dung lỗi. Nếu mục tiêu mới là liệt kê tất cả lỗi, cần được xác nhận; không gọi là refactor đơn thuần.

### Tình huống K — **Promise.all** thay **for await**

Để “gọn và nhanh”, nhóm chuyển loop gọi API tuần tự sang **Promise.all**.

**Chẩn đoán:** Đã thay đổi concurrency, áp lực lên provider, thứ tự và cách xử lý thất bại. Cần hợp đồng, rate limits và kiểm thử riêng. Không nằm trong phạm vi Split Loop thuần túy.

### Tình huống L — Nhiều pass nhưng đọc database mỗi lần

Bước tính tổng query DB, bước dựng preview query DB lần nữa, trong khi bản ghi có thể được sửa giữa hai truy vấn.

**Chẩn đoán:** Kết quả có thể không thuộc cùng snapshot. Cần xác nhận consistency, transaction/snapshot hoặc đọc một lần rồi xử lý từ collection ổn định; không áp nhiều lượt nguồn mutable một cách ngây thơ.

## 19. Bài tập tự kiểm tra

### Bài 1 — Xác định các mục đích

Một loop lọc học viên đã nghỉ, cộng tổng điểm, tìm người có điểm cao nhất và dựng bảng xuất CSV.

**Câu hỏi:** Những nhiệm vụ nào có thể tách? Cần kiểm tra điều gì trước?

**Gợi ý:** Lọc, tổng hợp, tìm max, projection là các mục đích khác nhau. Cần xem input có duyệt lại được, thứ tự CSV, làm tròn điểm, quy tắc học viên nghỉ, nguồn dữ liệu mutable và hiệu năng. Có thể tách thành **selectEligible**, **calculateSummary** và **buildExportRows** nếu hợp đồng cho phép.

### Bài 2 — Không nên Split Loop theo kiểu giai đoạn

~~~typescript
for (const job of jobs) {
  await save(job);
  await publish(job.id);
}
~~~

**Câu hỏi:** Tại sao không được mặc định đổi thành một loop save tất cả rồi một loop publish tất cả?

**Gợi ý:** Thứ tự side effect và đường lỗi một phần đổi. Nếu save job thứ hai fail, bản cũ có thể đã publish job đầu; bản mới chưa publish. Cần xác nhận hợp đồng và phương án transaction/outbox/idempotency.

### Bài 3 — Thay **continue** làm sai subtotal

Hàm ban đầu **continue** khi quantity <= 0. Sau refactor, **calculateTotals(lines)** lại nhận cả input gốc.

**Câu hỏi:** Sai ở đâu?

**Gợi ý:** Dòng không hợp lệ không còn được loại khỏi tổng. Phải truyền tập **accepted** hoặc áp đúng một predicate có contract rõ; kiểm thử quantity 0 và âm.

### Bài 4 — Một loop hai tổng có phải smell?

Hàm **calculateTotals** ở mục 5 tính cả subtotal và taxableSubtotal trong một lượt.

**Câu hỏi:** Vì sao bài không tách thêm thành hai loop?

**Gợi ý:** Cả hai phục vụ cùng một trách nhiệm tính tổng, cùng dùng lineTotalVnd và cùng thứ tự input. Tách riêng có thể tăng lượt duyệt mà không làm mục đích rõ hơn.

### Bài 5 — **reduce** có tự chữa code smell?

Một developer thay toàn bộ vòng lặp phức tạp bằng một **reduce** dài 50 dòng với accumulator chứa tám mảng và sáu số.

**Câu hỏi:** Vì sao vẫn có thể là Confusing Loop?

**Gợi ý:** Đã đổi cú pháp nhưng không tách trách nhiệm hoặc phụ thuộc. Cần xem tên các bước, invariant và mối quan hệ giữa accumulator, không chấm điểm theo việc có dùng **reduce**.

### Bài 6 — Iterator bị tiêu thụ

Một generator trả bản ghi từ file. Nhóm chạy loop thứ nhất validate, loop thứ hai aggregate trên cùng object generator.

**Câu hỏi:** Kết quả thứ hai có đáng tin không?

**Gợi ý:** Không; generator có thể đã cạn. Một-pass collector hoặc buffering với kiểm soát kích thước phù hợp; nếu mở lại file, cần biết nguồn có thay đổi hay không.

### Bài 7 — Dừng sớm với **find**

Code cũ dùng **find** để lấy học viên đầu tiên không đạt. Sau refactor dùng **filter**, rồi chọn phần tử đầu.

**Câu hỏi:** Điều gì đổi?

**Gợi ý:** **filter** duyệt và phân bổ cho toàn bộ phần tử, mất short-circuit. Nếu predicate có side effect hoặc throw, hành vi cũng có thể đổi. Dùng **find** khi hợp đồng là tìm đầu tiên.

### Bài 8 — Thứ tự lỗi thay đổi

Code cũ cho mỗi item chạy normalize rồi validate; code mới normalize tất cả trước và validate tất cả sau.

**Câu hỏi:** Có bảo toàn ngoại lệ quan sát được không?

**Gợi ý:** Chưa chắc. Một lỗi validate ở item đầu có thể bị lỗi normalize ở item sau vượt trước. Phải test input có nhiều loại lỗi và xác nhận ưu tiên.

### Bài 9 — Dữ liệu bị sửa giữa các pass

Bước 1 tính tổng từ database, bước 2 dựng preview bằng truy vấn khác, giữa hai bước giá thay đổi.

**Câu hỏi:** Vì sao hai kết quả có thể không khớp?

**Gợi ý:** Không có cùng snapshot. Cần transaction với isolation phù hợp, đọc một lần sang dữ liệu ổn định hoặc versioning theo hợp đồng; nhiều loop trong RAM không tương đương hai truy vấn nguồn mutable.

### Bài 10 — Performance của nhiều pass

Một loop **O(n)** được đổi thành bốn loop, mỗi loop **O(n)**, trên mảng trong bộ nhớ.

**Câu hỏi:** Độ phức tạp tiệm cận mới là gì? Có chắc chậm gấp bốn không?

**Gợi ý:** Vẫn **O(n)** với số lượt cố định; chi phí thực tế phụ thuộc công việc từng lượt, cache, memory và allocation. Đo với workload thật nếu đây là hot path.

### Bài 11 — Tác dụng phụ không thể song song tùy ý

Loop cũ dùng **await** tuần tự để gửi thông báo. Team thay bằng **Promise.all(items.map(send))**.

**Câu hỏi:** Đó có còn là refactoring bảo toàn hành vi?

**Gợi ý:** Không chắc; thứ tự thực thi/hoàn tất, concurrency, rate limit và failure semantics thay đổi. Cần chấp thuận và kiểm thử riêng.

### Bài 12 — Tìm một thay đổi nhỏ nhất

Loop chỉ mười dòng, nhưng biến **value** lần đầu là lineTotal, lần hai là taxAmount.

**Câu hỏi:** Có cần nhiều pass hoặc tạo class không?

**Gợi ý:** Chưa chắc. Đổi thành **lineTotalVnd** và **lineTaxVnd**, giữ một loop và test phép làm tròn có thể đủ. Chọn thay đổi giải quyết đúng chỗ gây khó hiểu.

### Bài 13 — Thống kê của một triệu số

Một loop thuần tính min, max và sum. Không có I/O; mục tiêu là thống kê một tập dữ liệu lớn.

**Câu hỏi:** Bạn giữ một pass hay tách ba pass?

**Gợi ý:** Cả hai có thể đúng. Nếu code hiện tại rõ và tải lớn, một pass với accumulator nhỏ có thể tốt. Nếu các phép tính độc lập được dùng/test riêng và chi phí chấp nhận được, tách có thể giúp bảo trì. Đánh giá theo hợp đồng và số đo, không theo khẩu hiệu.

### Bài 14 — Sort làm đổi input

Để “tách bước”, developer viết **const sorted = items.sort(compare)** rồi chuyển sorted sang builder.

**Câu hỏi:** Tại sao caller có thể bị ảnh hưởng?

**Gợi ý:** Array.sort sửa tại chỗ. **sorted** và **items** cùng mảng; thứ tự của caller đổi. Nếu cần snapshot/sort riêng, dùng bản sao và test giữ input gốc.

### Bài 15 — Cùng filter hay filter khác nhau?

Một quy tắc mới cho biết dòng quantity = 0 vẫn phải xuất hiện trên preview để người dùng sửa, nhưng không được tính vào subtotal.

**Câu hỏi:** Có nên tiếp tục truyền cùng **accepted** cho mọi bước?

**Gợi ý:** Không nếu hợp đồng đầu ra đã khác nhau. Tách nguồn dữ liệu cho **subtotal** và **preview** theo tên/điều kiện rõ; sửa test. Đây là thay đổi nghiệp vụ chứ không chỉ sửa cách trình bày.

## 20. Mẫu ghi chú chẩn đoán trong code review

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| **Vòng lặp đang xem** | Nó xử lý collection, generator, truy vấn DB hay stream? |
| **Mục đích đang trộn** | Validation, filtering, aggregation, search, transformation, mutation, I/O? |
| **Đầu vào và output** | Những collection/biến nào được tạo, đọc, sửa và trả ra? |
| **Trường hợp bị bỏ qua** | **continue/return/break** đang ảnh hưởng kết quả nào? |
| **Bất biến và thứ tự** | Có yêu cầu về thứ tự output, lý do lỗi, trình tự state và side effect không? |
| **Phụ thuộc giữa các bước** | Bước sau có cần kết quả/trạng thái của bước trước ngay trên cùng item không? |
| **Nguồn có đọc lại được?** | Array ổn định, iterator một lần, stream, DB có snapshot hay dữ liệu mutable? |
| **Đường side effect** | Save, publish, notify, log, transaction, retry, idempotency có bị đổi thứ tự không? |
| **Lựa chọn nhỏ nhất** | Rename biến, Extract Function, Split Loop, pipeline, state machine hay giữ nguyên? |
| **Bằng chứng correctness** | Expected result, test trước/sau, case biên, missing/duplicate, thứ tự và exception. |
| **Bằng chứng hiệu năng** | Kích thước dữ liệu, số lượt duyệt, memory, allocation, hot path và benchmark. |
| **Phản chứng** | Một-pass invariant, early exit, streaming hoặc order dependency khiến split nguy hiểm? |
| **Tiêu chí thành công** | Người đọc hiểu từng mục đích; thay một chính sách có phạm vi rõ; hành vi và tải đáp ứng contract. |

## Ghi nhớ

- **Confusing Loops** không có nghĩa “vòng lặp dài” hoặc “có nhiều if”. Dấu hiệu đáng chú ý là **nhiều mục đích và trạng thái khó suy luận** bị trộn trong cùng một lượt.
- **Tách mục đích không nhất thiết tách lượt duyệt**. Khi cần giữ thứ tự từng item hoặc xử lý stream, trích xuất helper trong một pass có thể phù hợp hơn.
- **Split Loop** có ích khi các bước độc lập, đầu vào có thể duyệt lại và không có thay đổi ngầm về lỗi/side effect.
- **Pipeline filter/map/reduce** diễn đạt luồng dữ liệu thuần khá tốt, nhưng một **reduce** lớn chỉ là vòng lặp phức tạp dưới cú pháp khác.
- **Bảo toàn hợp đồng trước khi tối ưu hình thức**: điều kiện **continue**, thứ tự đầu ra, giá trị 0, short-circuit, thời điểm throw, numeric rounding và thứ tự save/publish cần được kiểm tra.
- **Nhiều lượt O(n) vẫn là O(n)** với số lượt cố định, nhưng chi phí thời gian/bộ nhớ thực tế có thể quan trọng; đo khi có ràng buộc tải.
- **Nguồn stream và database không giống mảng ổn định**. Iterator có thể chỉ đọc một lần; truy vấn lặp có thể trả hai snapshot khác nhau.
- **Không tách cơ học để đẻ thêm class**. Chọn mức tách giúp một người bảo trì hiểu, test và thay đổi đúng một trách nhiệm với ít phụ thuộc ngầm hơn.

Khi chuẩn bị sửa một vòng lặp, hãy hỏi ba câu theo thứ tự: **“Mỗi đoạn đang làm một mục đích nào?”, “Nếu thay đổi thứ tự hoặc số lượt duyệt, hành vi quan sát được nào sẽ khác?”, “Mức tách nhỏ nhất nào giúp đọc và kiểm chứng tốt hơn?”**. Chỉ khi các câu trả lời được xác nhận bằng ngữ cảnh, dữ liệu và test, việc tách bước mới là một refactoring có giá trị thay vì một thay đổi cú pháp.
