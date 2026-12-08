# Đọc kết quả phát hiện mã trùng lặp và giới hạn của phép so sánh

> **Chương:** Công cụ và chỉ số  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Công cụ phát hiện mã trùng lặp có thể tìm những đoạn code giống nhau, nhóm các đoạn thành clone và tính số dòng hoặc tỷ lệ bị trùng. Báo cáo đó rất hữu ích để khoanh vùng **Duplicate Code**, nhưng không tự trả lời câu hỏi quan trọng nhất: hai đoạn giống nhau có đang biểu diễn **cùng một quy tắc và cùng một lý do thay đổi** hay không?

Ví dụ, hai module có thể cùng kiểm tra một điều kiện như `quantity > 0` vì cả hai đều cần xác thực đầu vào. Chúng có thể là bản sao nên được chia sẻ. Nhưng hai đoạn cùng có cú pháp `amount * rate` có thể thuộc hai chính sách khác nhau: tính thuế và tính phí vận chuyển. Gộp chúng thành một helper chung chỉ vì token giống nhau có thể tạo coupling sai.

Ngược lại, hai cách triển khai cùng một quy tắc có thể khác cú pháp: một nơi dùng `if/else`, nơi khác dùng biểu thức toán học hoặc một bảng tra cứu. Công cụ so sánh token có thể không phát hiện ra **semantic clone** này.

Bài học này hướng dẫn đọc báo cáo clone detection như một nguồn bằng chứng. Ta sẽ phân biệt các mức độ trùng lặp, hiểu cách token/AST/semantic analysis hoạt động, diễn giải các metric, nhận diện false positive và false negative, rồi xác minh bằng ngữ cảnh, caller, test và lịch sử thay đổi trước khi chọn refactoring.

Sau bài học, bạn có thể:

- Phân biệt clone Type-1, Type-2, Type-3 và Type-4.
- Hiểu sự khác nhau giữa so sánh dòng, token, AST và hành vi.
- Đọc các trường phổ biến trong báo cáo jscpd, PMD CPD hoặc nền tảng phân tích mã.
- Phân biệt clone pair, clone group, duplicated block, duplicated lines và duplicated lines density.
- Đánh giá ảnh hưởng của ngưỡng số dòng, số token, phạm vi quét và file bị loại trừ.
- Nhận diện false positive do boilerplate, generated code, test fixture và cấu trúc có cú pháp giống nhau.
- Nhận diện false negative do khác tên, khác thuật toán, khác ngôn ngữ hoặc ngưỡng phát hiện.
- Kết hợp báo cáo với owner, lý do thay đổi, churn, defect history và test.
- Chọn Extract Function, Extract Class, parameterization, strategy hoặc giữ code riêng khi ngữ nghĩa khác nhau.
- Thiết lập baseline và kiểm tra clone mới trong CI mà không chạy theo mục tiêu “zero duplication” máy móc.

## 1. Mã trùng lặp là gì và vì sao công cụ cần so sánh?

**Code clone** là hai hoặc nhiều đoạn code có mức tương đồng đủ lớn theo một tiêu chí so sánh. Tiêu chí ấy có thể là văn bản, token, cấu trúc cú pháp hoặc ngữ nghĩa.

Một đoạn code có thể trùng lặp theo nhiều cách:

- Hai đoạn giống hệt từng dòng.
- Hai đoạn giống nhau sau khi đổi tên biến hoặc literal.
- Hai đoạn có thêm/bớt vài câu lệnh nhưng vẫn cùng cấu trúc.
- Hai đoạn dùng cách viết khác nhau nhưng thực hiện cùng một chức năng.

Công cụ phải chọn một cách biểu diễn code, rồi xác định **đoạn nào đủ giống để báo cáo**. Mỗi lựa chọn tạo ra khả năng phát hiện và giới hạn khác nhau.

### 1.1. Ví dụ hai bản sao rõ ràng

```ts
function calculateStandardFeeA(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}

function calculateStandardFeeB(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}
```

Hai hàm có cùng logic, cùng hằng số và cùng thứ tự điều kiện. Nếu chính sách phí chuẩn thay đổi, hai nơi có thể phải được cập nhật đồng thời. Đây là ứng viên Duplicate Code mạnh, nhưng vẫn cần kiểm tra hai hàm có cùng contract, cùng owner và cùng phạm vi áp dụng hay không.

### 1.2. Ví dụ giống cú pháp nhưng khác ngữ nghĩa

```ts
function isInvoiceTaxable(amountCents: number): boolean {
  return amountCents > 0;
}

function isRefundEligible(amountCents: number): boolean {
  return amountCents > 0;
}
```

Hai điều kiện giống nhau, nhưng một hàm hỏi hóa đơn có giá trị chịu thuế, hàm kia hỏi khoản hoàn tiền có đủ điều kiện. Nếu quy tắc phát triển khác nhau, chia sẻ một helper như `isPositiveAmount` có thể chỉ làm mờ ngữ nghĩa. Trước khi gộp, cần xác định đây là **cùng một invariant** hay hai quyết định nghiệp vụ độc lập tình cờ có cùng biểu thức.

## 2. Bốn mức độ clone thường dùng

Một phân loại phổ biến trong nghiên cứu code clone chia thành Type-1 tới Type-4. Các nhãn này giúp mô tả mức tương đồng, nhưng **không phải thang điểm chất lượng** và không phải mọi công cụ đều phát hiện đủ bốn loại.

| Loại | Mô tả | Ví dụ biến đổi | Công cụ thường phù hợp |
| --- | --- | --- | --- |
| **Type-1** | Gần như giống hệt, bỏ qua khác biệt whitespace/comment/format | Thụt lề, xuống dòng, comment | Text/token |
| **Type-2** | Cấu trúc giống, thay identifier/literal/type theo quy tắc chuẩn hóa | `customerId` đổi thành `userId`, `10` đổi thành `20` | Token normalization, AST |
| **Type-3** | Đoạn gần giống nhưng có thêm/bớt/thay một số câu lệnh | Một bản có thêm audit log hoặc validation | Token/AST với ngưỡng tương đồng |
| **Type-4** | Cùng chức năng/ngữ nghĩa nhưng cấu trúc cú pháp có thể khác đáng kể | Vòng lặp đổi thành map/reduce hoặc thuật toán khác | Semantic/behavioral analysis, test và review |

### 2.1. Type-1: khác định dạng, cùng nội dung

```ts
// Version A
if (order.status === "PAID") {
  return true;
}

// Version B
if(order.status==="PAID"){return true;}
```

Một bộ so sánh bỏ qua khoảng trắng và comment có thể xem hai đoạn là trùng. Đây thường là loại dễ phát hiện.

### 2.2. Type-2: đổi tên và literal

```ts
function canShipOrder(order: Order): boolean {
  return order.status === "READY" && order.weightGrams <= 5000;
}

function canShipParcel(parcel: Parcel): boolean {
  return parcel.status === "READY" && parcel.weightGrams <= 5000;
}
```

Tên hàm, biến và type khác nhau, nhưng cấu trúc điều kiện tương tự. Một công cụ chuẩn hóa identifier có thể phát hiện. Tuy nhiên, phải kiểm tra `Order` và `Parcel` có cùng chính sách hay không.

### 2.3. Type-3: clone có chỉnh sửa

```ts
function canShipStandard(order: Order): boolean {
  if (order.status !== "READY") return false;
  if (order.weightGrams > 5000) return false;
  return true;
}

function canShipExpress(order: Order): boolean {
  if (order.status !== "READY") return false;
  if (order.weightGrams > 3000) return false;
  if (order.destination === "REMOTE") return false;
  return true;
}
```

Hai đoạn có cấu trúc tương tự nhưng khác giới hạn và một điều kiện. Đây có thể là hai policy gần nhau, hoặc hai nhánh có một phần logic chung. Báo cáo clone không nói phần nào nên chia sẻ.

### 2.4. Type-4: cùng chức năng, khác cấu trúc

```ts
function totalWithLoop(values: number[]): number {
  let total = 0;
  for (const value of values) total += value;
  return total;
}

function totalWithReduce(values: number[]): number {
  return values.reduce((sum, value) => sum + value, 0);
}
```

Hai hàm cùng tính tổng nhưng token/AST khác nhau. Công cụ token-based có thể không nhóm chúng. Để phát hiện semantic clone cần phân tích sâu hơn, và ngay cả phân tích nâng cao cũng không thể chứng minh tương đương cho mọi input một cách tổng quát trong trường hợp chương trình tùy ý.

### 2.5. Không suy ra quyết định refactoring chỉ từ loại clone

- Type-1/Type-2 thường dễ nhận ra bản sao cú pháp, nhưng vẫn cần kiểm tra trách nhiệm.
- Type-3 có thể là policy tương tự với ngoại lệ hợp lệ; không nên ép một helper có nhiều cờ.
- Type-4 có thể là cơ hội dùng chung một abstraction, nhưng cần test hành vi và đặc tả.
- Clone trong test có thể có chủ đích để mỗi test tự mô tả dữ liệu.
- Clone ở generated code thường nên sửa nguồn sinh mã, không chỉnh file sinh ra.

## 3. Công cụ so sánh những gì?

Không phải mọi công cụ đều đọc code theo cùng cách. Cách biểu diễn đầu vào quyết định những gì được phát hiện, tốc độ, độ chính xác và cách kết quả được trình bày.

### 3.1. So sánh dòng/văn bản

Cách đơn giản là so sánh text hoặc các dòng sau khi chuẩn hóa khoảng trắng.

**Ưu điểm:**

- Nhanh và dễ triển khai.
- Có thể áp dụng cho nhiều loại file.
- Phát hiện tốt bản sao gần như nguyên văn.

**Giới hạn:**

- Đổi tên biến có thể làm giảm mức tương đồng.
- Formatting khác nhau có thể tạo khác biệt giả nếu normalization yếu.
- Không hiểu scope, AST hoặc ngữ nghĩa.
- Có thể coi comment/template lặp là code trùng.

### 3.2. So sánh token

Lexer chuyển code thành chuỗi token: keyword, identifier, operator, literal và punctuation. Công cụ có thể chuẩn hóa một số token rồi tìm chuỗi dài giống nhau.

Ví dụ:

```ts
const subtotal = unitPrice * quantity;
const tax = subtotal * rate;
return subtotal + tax;
```

Sau tokenization, formatter không còn quan trọng bằng text comparison. Một công cụ có thể chuẩn hóa identifier để nhận ra cấu trúc tương tự dù tên biến khác.

**Giới hạn:** token stream vẫn không hiểu đầy đủ scope, kiểu, điều kiện nghiệp vụ và tác dụng phụ. Hai đoạn cùng token không nhất thiết có cùng ý nghĩa.

### 3.3. So sánh AST

Parser tạo **Abstract Syntax Tree (AST)**, biểu diễn cấu trúc cú pháp: function, condition, call, loop, expression, block. Công cụ có thể chuẩn hóa tên biến và so sánh cây.

AST giúp nhận ra các đoạn có formatting khác nhau và có thể phát hiện một số biến thể Type-2/Type-3 tốt hơn. Tuy nhiên:

- Parser phải hỗ trợ đúng ngôn ngữ và version.
- Macro, generated syntax, decorators hoặc language extensions có thể cần xử lý riêng.
- Cùng AST không có nghĩa cùng hành vi nếu dependency, state hoặc input khác nhau.
- AST khác nhau có thể vẫn tính cùng chức năng.

### 3.4. Program dependence graph và semantic analysis

Một số phương pháp nghiên cứu sâu hơn so sánh luồng dữ liệu, luồng điều khiển, dependency graph hoặc hành vi. Chúng có thể hỗ trợ tìm clone khó nhận ra bằng token.

Nhưng semantic analysis thường tốn tài nguyên và phụ thuộc giả định về input/environment. **Không có một công cụ tổng quát nào có thể chứng minh mọi cặp chương trình tùy ý là tương đương về hành vi.** Vì vậy, báo cáo Type-4 thường cần review, đặc tả, test hoặc phân tích domain bổ sung.

### 3.5. Bảng chọn cách so sánh

| Cách so sánh | Bắt tốt | Dễ bỏ sót | Chi phí/độ phức tạp |
| --- | --- | --- | --- |
| Text/line | Bản sao nguyên văn | Đổi tên, format, cách viết khác | Thấp |
| Token | Type-1, một phần Type-2/3 | Semantic clone, cấu trúc quá khác | Thấp đến trung bình |
| AST | Cấu trúc tương tự, rename/format | Khác thuật toán, khác cấu trúc | Trung bình |
| Dependency/semantic | Một số clone Type-4 | Hành vi phụ thuộc runtime/ngoại cảnh | Cao |
| Test/property-based | Khác biệt hành vi trên miền input đã kiểm thử | Input chưa được tạo hoặc oracle yếu | Tùy phạm vi |

## 4. Đọc một báo cáo clone detection

Một báo cáo có thể hiển thị các thông tin như:

- **Clone group:** nhóm các đoạn được công cụ xem là tương đồng.
- **Clone pair:** một cặp đoạn trong nhóm.
- **File/path:** đường dẫn chứa đoạn.
- **Start/end line:** phạm vi dòng.
- **Token count:** số token trong đoạn.
- **Line count:** số dòng được tính.
- **Similarity:** tỷ lệ tương đồng theo thuật toán của công cụ.
- **Duplicated lines:** số dòng được công cụ tính là trùng.
- **Duplicated blocks:** số block được phát hiện.
- **Duplicated files:** số file có ít nhất một clone.
- **Threshold/minimum size:** ngưỡng để một đoạn được báo cáo.
- **Excluded paths:** file/thư mục bị bỏ qua.

Tên trường và cách tính có thể khác theo phiên bản/công cụ. Luôn đọc schema/report documentation của tool đang chạy và lưu cấu hình cùng kết quả.

### 4.1. Ví dụ report minh họa

Báo cáo JSON giả lập:

```json
{
  "cloneGroups": [
    {
      "id": "clone-001",
      "similarity": 100,
      "tokens": 68,
      "fragments": [
        {
          "file": "src/orders/standard-fee.ts",
          "startLine": 12,
          "endLine": 23
        },
        {
          "file": "src/checkout/standard-fee.ts",
          "startLine": 8,
          "endLine": 19
        }
      ]
    }
  ],
  "summary": {
    "duplicatedBlocks": 1,
    "duplicatedLines": 12,
    "duplicatedFiles": 2,
    "totalLines": 840,
    "duplicatedLinesDensity": 1.43
  }
}
```

Đây là **dữ liệu giả để hướng dẫn cách đọc**, không phải output của một repository hoặc công cụ cụ thể.

Có thể diễn giải:

1. Tool báo một clone group chứa hai fragment.
2. Hai fragment được đánh similarity 100 theo cách tính của report.
3. Mỗi fragment có khoảng 12 dòng theo phạm vi hiển thị.
4. Summary báo 12 duplicated lines trong 840 total lines, tỷ lệ khoảng 1,43% theo phép tính giả lập.
5. Ta vẫn phải mở hai đoạn code, xem caller và xác định chúng có cùng policy không.

Không nên kết luận “1,43% là xấu” hoặc “dưới 5% là tốt” nếu chưa có baseline, phạm vi ngôn ngữ, mức nhiễu và mục tiêu dự án.

### 4.2. Clone group và clone pair không phải cùng một con số

Nếu một group có ba fragment A, B, C, số cặp có thể là A-B, A-C, B-C — tổng ba pair. Nếu group có bốn fragment, số pair tiềm năng là sáu. Một công cụ có thể trình bày group, pair hoặc fragment theo cách riêng.

Do đó:

- Số **clone groups** không phải số bản sao.
- Số **clone pairs** có thể tăng nhanh khi một pattern xuất hiện ở nhiều file.
- Số **duplicated lines** có thể đếm phần trùng theo thuật toán, không nhất thiết là tổng mọi dòng trong mọi fragment.
- Không cộng các line count của từng fragment một cách tùy tiện vì có thể đếm một đoạn nhiều lần.

Khi so sánh giữa hai lần chạy, phải dùng **cùng tool, cùng version, cùng config và cùng định nghĩa metric**.

### 4.3. Similarity 100% không có nghĩa tương đương nghiệp vụ

Similarity 100 có thể chỉ nói token/fragment được so sánh khớp hoàn toàn sau normalization. Nó không chứng minh:

- Hai hàm nhận cùng miền input.
- Hai caller có cùng authorization.
- Hai đoạn có cùng side effects.
- Hai policy có cùng owner.
- Hai đoạn sẽ thay đổi cùng lúc.
- Gộp chúng sẽ giảm coupling.

Ngược lại, similarity thấp không chứng minh chúng không trùng về ý nghĩa. Đây là **điểm số của thuật toán**, không phải điểm chất lượng thiết kế.

## 5. Hiểu các metric phổ biến

### 5.1. Duplicated lines

Số dòng được tool xem là thuộc các đoạn trùng lặp theo thuật toán và quy tắc đếm của nó. Cần biết tool đếm dòng ở một phía, mọi phía hay theo clone group; không giả định cách tính giống nhau.

### 5.2. Duplicated blocks

Số đoạn/block được phát hiện. Một block có thể gồm nhiều dòng, nhiều token hoặc node AST. Thay đổi minimum size có thể làm số block thay đổi đáng kể.

### 5.3. Duplicated files

Số file có chứa ít nhất một đoạn bị phát hiện trùng. Metric này cho biết độ lan rộng của clone, nhưng không cho biết mỗi file chứa bao nhiêu logic quan trọng.

### 5.4. Duplicated lines density

Một tỷ lệ thường gặp là:

\[
\text{Duplicated Lines Density} =
\frac{\text{Duplicated Lines}}{\text{Lines of Code}} \times 100\%
\]

Một số nền tảng dùng metric và denominator cụ thể, ví dụ executable/non-comment lines; cần xác minh định nghĩa của công cụ. Không so sánh tỷ lệ của hai nền tảng nếu denominator khác nhau.

Ví dụ giả lập:

- 120 dòng trùng trên 8.000 dòng được tính.
- Density = 120 / 8.000 × 100% = 1,5%.

Nếu thêm 4.000 dòng code mới không trùng mà giữ nguyên 120 dòng trùng, density giảm còn 1%. Điều đó **không có nghĩa clone cũ đã được xử lý**; denominator đã tăng.

### 5.5. Clone age và churn

Nếu hệ thống hoặc dashboard cho phép, có thể xem:

- Clone tồn tại bao lâu.
- Clone block bị sửa bao nhiêu lần.
- Hai clone có thường được sửa cùng commit không.
- Một phía đã đổi nhưng phía còn lại chưa đổi.
- Clone liên quan tới bug hoặc incident nào.

Những tín hiệu này giúp ưu tiên clone có rủi ro. Một đoạn trùng ít được sửa có thể ít cấp bách hơn một đoạn policy quan trọng thường xuyên thay đổi.

### 5.6. Metric không thể thay thế bối cảnh

| Metric | Câu hỏi hữu ích | Câu hỏi metric không trả lời |
| --- | --- | --- |
| Duplicated lines | Bao nhiêu dòng được báo là trùng? | Có nên trích helper không? |
| Density | Clone chiếm tỷ lệ nào trong phạm vi? | Clone có gây bug không? |
| Clone groups | Có bao nhiêu nhóm đoạn tương đồng? | Có bao nhiêu policy độc lập? |
| Similarity | Hai đoạn giống đến mức nào theo tool? | Chúng có cùng ngữ nghĩa không? |
| Churn | Đoạn thay đổi thường xuyên không? | Ai sở hữu contract? |
| Co-change | Các đoạn có hay đổi cùng nhau không? | Tương quan đó có phải coupling xấu không? |
| Test coverage | Có test chạy qua code không? | Test có oracle đúng và bao phủ edge case không? |

## 6. Ngưỡng phát hiện ảnh hưởng kết quả như thế nào?

Công cụ thường có minimum lines, minimum tokens hoặc ngưỡng similarity. Ngưỡng quá thấp có thể tạo nhiều cảnh báo nhiễu; ngưỡng quá cao có thể bỏ sót clone đáng quan tâm.

### 6.1. Minimum lines và minimum tokens

Một công cụ token-based có thể bỏ qua đoạn ngắn hơn ngưỡng. Ví dụ:

- `minimum tokens = 20`: các đoạn ngắn hơn có thể không xuất hiện.
- `minimum lines = 5`: các đoạn dưới 5 dòng có thể bị loại.
- Nếu tăng threshold, report có thể ít clone hơn dù code không thay đổi.

Ngưỡng là **tham số lọc**, không phải định nghĩa “duplicate có hại”. Một đoạn 4 dòng chứa quy tắc bảo mật quan trọng vẫn có thể đáng xem xét; một đoạn 40 dòng boilerplate có thể không nên trích abstraction.

### 6.2. Similarity threshold

Một công cụ có thể cho phép nhóm các fragment tương đồng vượt một tỷ lệ nhất định. Giảm threshold thường làm tăng candidate và nhiễu; tăng threshold thường làm kết quả chặt hơn nhưng bỏ sót các clone có chỉnh sửa.

Không so sánh dashboard trước/sau nếu threshold đã đổi mà không ghi chú. Một báo cáo ít clone hơn có thể chỉ do **cấu hình phát hiện đã thay đổi**.

### 6.3. Phạm vi quét

Kết quả phụ thuộc file được đưa vào:

- Source code.
- Test code.
- Generated code.
- Vendor/dependency.
- Migration.
- Script và config.
- Các ngôn ngữ được tool hỗ trợ.

Nếu lần chạy này quét cả generated code nhưng lần sau loại generated code, metric không còn cùng phạm vi. Hãy lưu command/config và danh sách exclusions để kết quả có thể lặp lại.

### 6.4. Exclusion không phải xóa vấn đề

Loại một thư mục khỏi scan có thể hợp lý nếu nó chứa generated/vendor code. Nhưng nếu loại toàn bộ test, migration hoặc một module khó xử lý chỉ để giảm density, dashboard sẽ đẹp hơn mà rủi ro không giảm.

Mỗi exclusion nên có:

- Lý do cụ thể.
- Phạm vi chính xác.
- Người/nhóm sở hữu.
- Ngày xem xét lại nếu là ngoại lệ tạm thời.
- Bảo đảm nguồn sinh mã hoặc quy trình khác kiểm tra phần bị loại.

## 7. Ví dụ dùng công cụ và đọc kết quả

Các lệnh sau là **ví dụ minh họa**. Cú pháp, option và tên report có thể khác theo phiên bản đã cài; hãy kiểm tra `--help` hoặc tài liệu của đúng tool trong repository trước khi dùng.

### 7.1. jscpd

jscpd là công cụ phát hiện copy/paste code cho nhiều ngôn ngữ/định dạng, thường dùng cách so sánh token và có thể xuất các loại report. Ví dụ:

```bash
# Xem option của đúng phiên bản đang cài.
npx jscpd --help

# Ví dụ chạy trên source; điều chỉnh option theo --help.
npx jscpd src \
  --min-lines 5 \
  --min-tokens 50 \
  --reporters console,json \
  --output ./reports/clone-report
```

Khi đọc kết quả:

1. Xác định tool version và source scope.
2. Kiểm tra min-lines/min-tokens và exclusions.
3. Mở từng fragment trong cùng clone group.
4. Xem tên, caller, domain owner và test.
5. Ghi kết luận: cùng policy, boilerplate, generated hoặc cần điều tra thêm.

Không copy command vào CI mà chưa xác minh option và reporter của phiên bản thực tế.

### 7.2. PMD CPD

PMD CPD (Copy/Paste Detector) có thể chạy cho những ngôn ngữ mà phiên bản PMD hỗ trợ. Ví dụ minh họa cho Java:

```bash
# Xác minh phiên bản và cách gọi CLI.
pmd --version
pmd cpd --help

# Ví dụ cấu hình quét Java; kiểm tra option với phiên bản cài đặt.
pmd cpd \
  --minimum-tokens 100 \
  --dir src/main/java \
  --language java \
  --format xml
```

Báo cáo XML thường có thể chứa file, vị trí bắt đầu/kết thúc và các fragment liên quan. Dùng parser/report viewer để tổng hợp; không suy luận từ số pair nếu chưa hiểu cách tool đếm group.

### 7.3. Nền tảng phân tích chất lượng mã

Một nền tảng như SonarQube có thể trình bày metric duplication ở cấp project, module, file hoặc branch. Cách phát hiện phụ thuộc ngôn ngữ và cấu hình nền tảng. Khi xem dashboard:

- Xem metric cụ thể và denominator.
- Phân biệt overall code với new code.
- Xem branch/PR được phân tích.
- Kiểm tra exclusions và ngôn ngữ hỗ trợ.
- Mở danh sách duplicated blocks để xem fragment thực tế.
- Xác định report có cùng cấu hình với baseline không.

Một tỷ lệ duplication của **new code** có thể hữu ích để kiểm soát phần mới mà không buộc toàn bộ legacy code phải được sửa trong một lần. Nhưng gate phải được đặt theo bối cảnh và khả năng sửa thực tế.

### 7.4. Không kết hợp số liệu khác định nghĩa

Giả sử jscpd báo 120 duplicated lines và dashboard khác báo 1,5% density. Không thể mặc định lấy 120 chia cho tổng lines của dashboard nếu hai tool khác cách đếm. Muốn đối chiếu, cần cùng phạm vi, cùng ngôn ngữ, cùng loại file và cùng định nghĩa duplicated line.

## 8. False positive: báo trùng nhưng không nên gộp

**False positive trong triage** là candidate bị xem như duplicate có hại nhưng khi kiểm tra ngữ cảnh thì không nên refactor chung. Công cụ có thể đã phát hiện đúng sự giống nhau theo thuật toán; sai lầm nằm ở cách diễn giải ý nghĩa.

### 8.1. Boilerplate và cấu trúc bắt buộc

Các controller, DTO, schema mapping hoặc adapter có thể lặp cấu trúc vì framework hoặc protocol yêu cầu. Nếu mỗi đoạn đại diện một contract khác nhau, abstraction chung có thể gây coupling.

### 8.2. Test fixture và assertion

Nhiều test có cùng setup để dễ đọc độc lập. Có thể chia sẻ factory nếu giảm lặp mà không che dữ liệu quan trọng; nhưng không phải mọi đoạn test giống nhau đều nên gom vào một helper khổng lồ.

### 8.3. Generated code

Code sinh từ OpenAPI, protobuf, ORM hoặc compiler có thể lặp rất nhiều. Thường nên xử lý ở schema/template/code generator. Chỉnh trực tiếp file generated có thể bị ghi đè ở lần build sau.

### 8.4. Các nhánh switch/case có cấu trúc giống nhau

Nhiều case có thể cùng validate, map hoặc return. Nhưng nếu mỗi case là policy độc lập và có khả năng thay đổi riêng, một helper dùng nhiều cờ có thể làm code khó đọc hơn.

### 8.5. Hai miền có cùng công thức nhưng khác ý nghĩa

`calculateLateFee` và `calculateOverdueInterest` có thể đều dùng `principal * rate * days` nhưng khác đơn vị, ngày bắt đầu, rounding và điều kiện miễn trừ. Không gộp chỉ vì biểu thức giống nhau.

### 8.6. Copy có chủ đích để giữ độc lập

Một số module cần giữ implementation độc lập để tránh dependency giữa bounded contexts, package hoặc release cadence. Việc copy một đoạn nhỏ có thể là trade-off có chủ đích; cần ghi lý do và cách đồng bộ contract, không để bản sao trôi dạt không kiểm soát.

## 9. False negative: code trùng nhưng công cụ không báo

Một report sạch không có nghĩa hệ thống không có Duplicate Code.

### 9.1. Cùng logic nhưng tên và cấu trúc khác

Một nơi dùng loop, đoạn kia dùng map/reduce; một đoạn dùng if/else, đoạn kia dùng lookup table. Token similarity có thể thấp dù hành vi tương tự.

### 9.2. Quy tắc bị nhân bản dưới các literal khác nhau

Một nơi dùng `24 * 60 * 60 * 1000`, nơi khác dùng `Duration.ofHours(24)`, nơi thứ ba đọc config `CANCEL_WINDOW_HOURS`. Công cụ có thể không nhận ra cùng một policy.

### 9.3. Clone nằm ở nhiều ngôn ngữ

Backend TypeScript và worker Python có thể cùng thực hiện một quy tắc. Công cụ quét từng ngôn ngữ riêng có thể không so sánh xuyên ngôn ngữ.

### 9.4. Clone bị che bởi wrapper hoặc helper khác nhau

Hai đoạn gọi helper khác tên nhưng helper bên dưới cùng chứa một logic. Cần lần theo call graph và data flow, không chỉ nhìn block tại chỗ.

### 9.5. Ngưỡng hoặc exclusions loại mất candidate

Đoạn ngắn, file không nằm trong scan scope, generated/excluded directory hoặc ngôn ngữ chưa được hỗ trợ đều có thể bị bỏ sót.

### 9.6. Clone lịch sử đã bị tách

Sau một refactor, code không còn giống nhau về cú pháp nhưng hai module vẫn thay đổi vì cùng một quy tắc. Lịch sử commit, ticket và bug có thể tiết lộ sự phân tán mà clone detector hiện tại không thấy.

## 10. Từ clone candidate đến quyết định refactoring

Không nên refactor tự động mọi candidate. Với mỗi nhóm, hãy xác minh bốn câu hỏi:

1. **Ngữ nghĩa:** hai đoạn có cùng quyết định, cùng input domain và cùng edge cases không?
2. **Ownership:** cùng một module/team/policy có trách nhiệm với cả hai không?
3. **Change history:** khi quy tắc đổi, hai đoạn có thường cần sửa cùng nhau không?
4. **Contract:** caller có cần khác nhau về lỗi, authorization, side effect hoặc version không?

### 10.1. Ma trận triage

| Kết luận | Bằng chứng | Hướng xử lý |
| --- | --- | --- |
| Clone thật, cùng policy và owner | Cùng input semantics, edge cases và lý do thay đổi | Extract Function/Method/Policy |
| Clone có phần chung và ngoại lệ rõ | Một core chung, vài khác biệt có tên | Parameterize hoặc Strategy |
| Cú pháp giống nhưng khác domain | Owner và contract khác | Giữ riêng; ghi lý do |
| Generated/boilerplate | Có nguồn sinh mã hoặc protocol template | Sửa generator/schema hoặc chấp nhận |
| Test setup lặp | Fixture giống, dữ liệu test cần đọc rõ | Factory nhỏ, builder test hoặc giữ nguyên |
| Chưa đủ bằng chứng | Thiếu caller/history/test | Ghi candidate, chưa refactor |

### 10.2. Ví dụ: hai policy phí vận chuyển

Trước refactoring, hai module cùng tính phí chuẩn:

```ts
function feeForCheckout(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}

function feeForOrderSummary(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}
```

Nếu cả hai cùng áp **standard shipping policy** và có cùng owner, có thể trích hàm:

```ts
type ShippingWeight = number & { readonly __brand: "ShippingWeight" };

function calculateStandardShippingFee(
  weight: ShippingWeight
): number {
  if (!Number.isSafeInteger(weight) || weight <= 0) {
    throw new Error("Invalid weight");
  }
  if (weight <= 1000) return 2500;
  if (weight <= 5000) return 5000;
  return 9000;
}
```

Ở đây branded type chỉ là ví dụ để phân biệt đơn vị trong TypeScript; cần constructor/validator tạo ra giá trị `ShippingWeight` an toàn, không cast tùy tiện từ dữ liệu ngoài.

Nếu express shipping có giới hạn khác, đừng thêm cờ khó hiểu:

```ts
interface ShippingFeePolicy {
  calculate(weightGrams: number): number;
}

class StandardShippingFeePolicy implements ShippingFeePolicy {
  calculate(weightGrams: number): number {
    if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
      throw new Error("Invalid weight");
    }
    if (weightGrams <= 1000) return 2500;
    if (weightGrams <= 5000) return 5000;
    return 9000;
  }
}

class ExpressShippingFeePolicy implements ShippingFeePolicy {
  calculate(weightGrams: number): number {
    if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
      throw new Error("Invalid weight");
    }
    if (weightGrams <= 500) return 4500;
    if (weightGrams <= 3000) return 8000;
    return 14000;
  }
}
```

Cả hai policy có thể chia sẻ validation về weight nếu contract thực sự giống nhau, nhưng các mức phí và ngưỡng vẫn thuộc hai policy khác nhau. Có thể dùng một validator thuần nhỏ; không cần tạo framework pricing tổng quát nếu chưa có nhu cầu.

### 10.3. Khi parameterization trở thành abstraction sai

Một cách gộp thường thấy:

```ts
function calculateShippingFee(
  weightGrams: number,
  express: boolean,
  remoteZone: boolean,
  weekend: boolean,
  fragile: boolean
): number {
  // Rất nhiều nhánh theo các cờ.
  throw new Error("Implementation omitted");
}
```

Nhiều boolean tạo ra tổ hợp khó hiểu và làm thay đổi một policy có thể ảnh hưởng policy khác. Nếu biến thể có ngữ nghĩa và vòng đời riêng, Strategy hoặc các policy nhỏ có tên rõ thường dễ review hơn.

## 11. Xác minh bằng test và lịch sử thay đổi

### 11.1. Test phải có expected độc lập

Không chỉ viết test so hai hàm với nhau:

```ts
expect(feeForCheckout(1000)).toBe(feeForOrderSummary(1000));
```

Nếu cả hai cùng sai, test vẫn xanh. Hãy kiểm tra kết quả theo contract:

```ts
import { describe, expect, it } from "vitest";

describe("standard shipping fee policy", () => {
  it.each([
    [1, 2500],
    [1000, 2500],
    [1001, 5000],
    [5000, 5000],
    [5001, 9000]
  ])("weight %i grams has fee %i cents", (weight, expected) => {
    expect(
      new StandardShippingFeePolicy().calculate(weight)
    ).toBe(expected);
  });

  it("rejects invalid weights", () => {
    const policy = new StandardShippingFeePolicy();

    expect(() => policy.calculate(0)).toThrow("Invalid weight");
    expect(() => policy.calculate(-1)).toThrow("Invalid weight");
    expect(() => policy.calculate(Number.NaN)).toThrow("Invalid weight");
    expect(() => policy.calculate(1.5)).toThrow("Invalid weight");
  });
});
```

Test bao gồm điểm biên và dữ liệu sai. Nếu policy thực có zone, service level hoặc date effective, bổ sung case theo hợp đồng thay vì chỉ tăng coverage.

### 11.2. Characterization test trước khi trích code

Trước refactor, ghi lại output và lỗi của các caller đang hoạt động. Nếu phát hiện một bản sao có bug, không âm thầm biến bug thành contract; ghi rõ test nào là behavior mong muốn và thay đổi nào là bugfix.

### 11.3. Lịch sử Git cho biết clone có cùng lý do thay đổi không

```bash
# Tìm commit thay đổi biểu thức hoặc hằng số.
git log -G "weightGrams|5000|9000" -- src/

# Xem các file cùng đổi trong một commit.
git show --stat --oneline <commit>

# Đọc diff ở đúng hai fragment.
git show <commit> -- src/checkout/standard-fee.ts src/orders/standard-fee.ts

# Xem commit gần nhất thay đổi dòng hiện tại.
git blame -L 1,35 -- src/checkout/standard-fee.ts
```

Dùng lịch sử để hỏi:

- Hai đoạn có thường được sửa cùng một yêu cầu không?
- Một bên đã được cập nhật nhưng bên kia bị bỏ sót chưa?
- Hai đoạn thuộc cùng owner hay hai bounded contexts?
- Có khác biệt nào được thêm có chủ đích qua thời gian?
- Ticket/PR có nói rõ lý do thay đổi không?

Co-change là bằng chứng hỗ trợ, không chứng minh nhân quả. Hai file có thể cùng đổi do formatting, rename hoặc migration.

## 12. Ưu tiên candidate nào trước?

Không phải clone nào cũng đáng refactor ngay. Có thể xếp hạng candidate bằng một số yếu tố:

| Yếu tố | Ưu tiên cao khi |
| --- | --- |
| **Tác động nghiệp vụ** | Clone chứa pricing, authorization, validation, payment hoặc safety rule |
| **Churn** | Các fragment thường xuyên bị sửa |
| **Change amplification** | Một policy change phải sửa nhiều bản sao |
| **Defect history** | Đã từng bỏ sót một fragment hoặc tạo hành vi lệch |
| **Ownership** | Các bản sao có owner chung và contract giống nhau |
| **Testability** | Có thể khóa behavior trước khi gộp |
| **Refactor risk** | Có thể thay đổi theo bước nhỏ, rollback rõ |
| **Blast radius** | Clone được dùng bởi nhiều caller hoặc module quan trọng |

Một clone lớn nhưng nằm trong generated code có thể ít ưu tiên nếu generator được quản lý tốt. Một clone nhỏ trong authorization có thể ưu tiên cao vì rủi ro bảo mật.

### 12.1. Bảng quyết định đơn giản

Có thể chấm mức thấp/trung bình/cao cho:

- Rủi ro nếu hai bản sao lệch nhau.
- Tần suất thay đổi.
- Mức độ chắc chắn chúng có cùng semantics.
- Khả năng kiểm thử.
- Chi phí và blast radius của refactor.

Không cộng thành một điểm “chất lượng” tuyệt đối. Hãy dùng bảng để **giải thích tại sao chọn làm trước hoặc trì hoãn**, rồi review với owner.

## 13. Đưa clone detection vào CI mà không tạo metric gaming

Một pipeline có thể chạy clone detector trên new code hoặc toàn bộ source. Điều quan trọng là giữ cấu hình ổn định và review candidate mới.

### 13.1. Baseline trước, gate sau

Nếu repository legacy có nhiều clone, bật gate “không có duplicate nào” có thể chặn mọi PR và tạo áp lực loại trừ tùy tiện. Một cách thực tế:

1. Chạy tool và lưu baseline.
2. Xác minh phạm vi, exclusions và threshold.
3. Ưu tiên clone rủi ro cao trong backlog.
4. Theo dõi clone mới ở PR/new code.
5. Cho phép exception có lý do, owner và ngày xem xét.
6. Định kỳ xem lại baseline và config.

### 13.2. Gate theo candidate mới, không chỉ tổng density

Tổng density có thể giảm khi thêm nhiều code không trùng. Một PR vẫn có thể thêm bản sao quan trọng trong khi tổng tỷ lệ đẹp hơn. Vì vậy, review nên xem:

- Clone group mới được thêm.
- Duplicated blocks/lines trên changed files.
- Clone mới ở code nhạy cảm.
- Candidate bị bỏ qua theo exception.
- Thay đổi config/exclusions so với baseline.

### 13.3. Tránh metric gaming

Các hành vi làm đẹp report mà không giảm rủi ro:

- Tăng min-tokens/min-lines chỉ để ẩn clone nhỏ.
- Loại cả thư mục có nhiều cảnh báo mà không có lý do.
- Di chuyển code sang file generated giả.
- Tách một clone thành nhiều đoạn ngắn hơn ngưỡng.
- Thêm code không trùng để giảm density.
- Chỉ xử lý clone dễ mà bỏ qua policy có rủi ro cao.

Metric cần được xem cùng **chất lượng contract, defect history và khả năng thay đổi**.

## 14. Các lỗi thường gặp khi diễn giải kết quả

### 14.1. Coi similarity 100% là bắt buộc phải extract

Hai đoạn giống hoàn toàn có thể là hai contract khác nhau hoặc code generated. Mở code và xác định owner trước.

### 14.2. Coi similarity thấp là không có duplicate

Cùng một rule có thể viết bằng thuật toán, cú pháp hoặc ngôn ngữ khác nhau. Dùng history, call graph, test và domain knowledge.

### 14.3. Coi mọi duplicated line đều có trọng số như nhau

Một dòng boilerplate không giống một dòng quyết định quyền truy cập hoặc mức phí. Ưu tiên theo tác động và lý do thay đổi.

### 14.4. Gộp code để giảm số dòng

Một helper tổng quát với nhiều parameter/flag có thể khó hiểu hơn hai hàm riêng. Refactor cần làm rõ ngữ nghĩa, không chỉ rút ngắn file.

### 14.5. Chia sẻ code giữa bounded contexts không đúng owner

Hai module có thể cố ý sở hữu policy riêng vì khác contract, versioning hoặc nhịp release. Nếu cần đồng bộ, hãy chia sẻ **specification/contract** hoặc module có owner rõ thay vì import implementation nội bộ.

### 14.6. Bỏ qua test và side effects

Hai đoạn giống cú pháp nhưng một bên gửi event, một bên chỉ tính toán. Extract chung có thể làm side effect bị gọi ở nơi không mong muốn. So sánh cả dependencies, error behavior và observable effects.

### 14.7. Chỉ nhìn report summary

Summary không cho biết clone nằm ở đâu, đoạn nào trùng, phần nào khác và caller nào dùng. Mở từng fragment và xem toàn bộ function/context.

### 14.8. So sánh hai lần chạy khác cấu hình

Tool version, language parser, threshold, include/exclude và denominator khác nhau làm metric không thể so trực tiếp. Ghi lại cấu hình và version cùng report.

### 14.9. Dùng clone detector như công cụ tìm bug tự động

Clone detection tìm similarity, không chứng minh bug. Nó tạo candidate để con người điều tra, ưu tiên và kiểm chứng.

## 15. Workflow đọc report và ra quyết định

```mermaid
flowchart TD
    A["Chạy clone detector với config đã ghi nhận"] --> B["Đọc summary và phạm vi quét"]
    B --> C["Mở clone group và từng fragment"]
    C --> D["Xác định loại clone và cách so sánh"]
    D --> E["Đối chiếu caller, owner, contract, history"]
    E --> F{"Cùng ngữ nghĩa và lý do thay đổi?"}
    F -- "Không" --> G["Giữ riêng hoặc ghi exception có lý do"]
    F -- "Chưa rõ" --> H["Bổ sung test, hỏi owner, kiểm tra lịch sử"]
    H --> E
    F -- "Có" --> I["Khóa behavior bằng test"]
    I --> J["Chọn Extract Function, Policy, Strategy hoặc mapper"]
    J --> K["Refactor theo bước nhỏ"]
    K --> L["Chạy test và detector với cùng config"]
    L --> M{"Behavior đúng và rủi ro giảm?"}
    M -- "Không" --> N["Điều chỉnh abstraction hoặc rollback"]
    N --> E
    M -- "Có" --> O["Cập nhật baseline/CI và ghi quyết định"]
```

### Bước 1 — Chốt phạm vi và cấu hình

Ghi tool, version, commit, language, include/exclude, threshold và reporter. Không bắt đầu bằng việc so sánh hai report không cùng cấu hình.

### Bước 2 — Đọc summary

Xem duplicated lines, blocks, files, density và new code metrics nếu có. Xác định denominator và cách đếm của tool.

### Bước 3 — Mở fragment

Đọc đủ function/class, imports, caller và context. Không refactor chỉ từ một đoạn trích ngắn trong report.

### Bước 4 — Phân loại clone

Xác định Type-1/2/3/4 nếu đủ bằng chứng, đồng thời ghi cách tool đã so sánh. Nếu không biết, ghi “token clone candidate” thay vì tự gán Type-4.

### Bước 5 — Xác minh semantics và owner

So input, output, edge cases, errors, side effects, authorization, data ownership và lý do thay đổi. Hỏi module owner nếu contract không rõ.

### Bước 6 — Chọn xử lý

Extract function/policy khi cùng rule; Strategy khi có biến thể có tên; parameter object khi nhóm input có nghĩa; giữ riêng nếu domain/owner khác; xử lý generator nếu code được sinh.

### Bước 7 — Khóa behavior

Viết characterization/regression tests với expected độc lập, edge cases và error behavior. Nếu hai bản sao lệch nhau, quyết định behavior mong muốn trước khi gộp.

### Bước 8 — Refactor nhỏ và kiểm chứng

Chuyển một caller/clone group, chạy unit/integration/contract tests, sau đó chạy lại tool cùng config. Review dependency và API blast radius.

### Bước 9 — Cập nhật CI và exception

Ghi baseline, gate new clone theo khả năng team xử lý, lưu exception có owner/lý do. Không dùng exclusions để che vấn đề.

### Bước 10 — Đo kết quả thực tế

Theo dõi change amplification, bug do lệch bản sao, review effort và khả năng thay đổi. Metric duplication là một phần bằng chứng, không phải mục tiêu duy nhất.

## 16. Bài tập vận dụng

### Bài tập A — Hai fragment similarity 100%

Một report cho thấy hai hàm có 100% similarity. Một hàm được gọi trong checkout, hàm kia trong refund. Có nên extract?

*Gợi ý:* Chưa đủ. Xem chúng có cùng domain rule, input domain, edge cases và owner không. Nếu refund có contract riêng, giữ riêng dù token giống nhau.

### Bài tập B — Density giảm nhưng clone không đổi

Duplicated lines giữ nguyên 200, total lines tăng từ 10.000 lên 20.000, density giảm từ 2% xuống 1%. Chất lượng clone đã tốt hơn chưa?

*Gợi ý:* Không thể kết luận. Denominator tăng làm tỷ lệ giảm; số dòng trùng không đổi. Theo dõi cả absolute count, new clones và rủi ro của từng nhóm.

### Bài tập C — Clone Type-3 có ngoại lệ

Hai hàm validation giống nhau, nhưng một hàm cho phép khách VIP vượt giới hạn. Nên dùng một helper với boolean `isVip`?

*Gợi ý:* Xác định policy chung và ngoại lệ có tên. Có thể dùng policy/strategy hoặc tách bước eligibility; tránh cờ làm mờ ngữ nghĩa.

### Bài tập D — Báo cáo không phát hiện semantic clone

Backend TypeScript và worker Python cùng áp hạn hủy 24 giờ nhưng một bên dùng milliseconds, một bên dùng Duration. Token detector không báo. Làm sao điều tra?

*Gợi ý:* Tìm theo contract/ticket, call graph và tests; kiểm tra boundary/timezone/rounding. Clone detector đơn ngôn ngữ không đủ.

### Bài tập E — Generated code có nhiều clone

Một report phần lớn là generated API clients. Có nên loại chúng khỏi scan?

*Gợi ý:* Có thể loại khỏi metric source-level nếu có generator/schema được kiểm soát; vẫn cần kiểm tra nguồn sinh mã, version và contract. Ghi exclusion rõ, không xóa vấn đề khỏi mọi kiểm soát.

### Bài tập F — Minimum tokens tăng

Sau khi tăng min-tokens từ 40 lên 100, report giảm một nửa. Có phải refactor đã thành công?

*Gợi ý:* Không. Đây là thay đổi threshold. Chạy cùng config để so baseline hoặc ghi rõ thay đổi phương pháp đo.

### Bài tập G — Test fixture lặp

Năm test có cùng 8 dòng setup nhưng mỗi test cần dữ liệu cụ thể dễ đọc. Có nên extract factory?

*Gợi ý:* Có thể tạo factory có default rõ và cho override; nhưng giữ dữ liệu quan trọng ngay trong test nếu helper làm mất khả năng hiểu scenario. Không tối ưu clone metric bằng cách che test.

### Bài tập H — Hai đoạn code khác cú pháp

Một nơi dùng vòng lặp, nơi khác dùng reduce, cả hai tính cùng tổng. Tool không báo. Có cần gộp?

*Gợi ý:* Chỉ khi chúng có cùng lý do thay đổi và một owner phù hợp. Nếu phép tính đơn giản, duplication có thể không đáng tạo abstraction.

### Bài tập I — Clone có churn cao

Hai đoạn policy thường xuyên được sửa cùng commit và từng gây bug vì một nơi bị bỏ sót. Ưu tiên xử lý ra sao?

*Gợi ý:* Đây là candidate mạnh. Viết test cho contract chung, xác minh ngoại lệ, trích policy có owner rồi chuyển caller từng bước.

### Bài tập J — Clone có similarity thấp nhưng cùng rule

Một hàm throw lỗi khi quá hạn; hàm khác trả Boolean false khi quá hạn. Chúng có thể là clone không?

*Gợi ý:* Có thể cùng decision nhưng adapter contract khác nhau. Tách một hàm đánh giá eligibility trả result/reason, caller map sang throw hoặc Boolean nếu semantics thực sự chung.

### Bài tập K — Cross-language clone

Một service Java và một worker Python đều tính phí theo cùng bảng trọng lượng. Có thể dùng chung source code không?

*Gợi ý:* Không nhất thiết. Có thể chia sẻ specification, test vectors hoặc service contract. Đừng ép một runtime/library chung nếu deployment và ownership khác.

### Bài tập L — CI chặn PR vì clone cũ

Một PR không tạo clone mới nhưng toàn bộ project vẫn vượt ngưỡng density do legacy code. Nên xử lý thế nào?

*Gợi ý:* Dùng baseline/new-code gate, tách backlog rủi ro cao và exception có owner. Không yêu cầu PR không liên quan phải refactor toàn bộ legacy.

### Phiếu triage báo cáo clone

```text
Tool/version:                Tên và version đã chạy
Commit/scope:                 SHA, branch, ngôn ngữ, thư mục
Configuration:               min-lines, min-tokens, similarity, exclusions
Metric definition:            Duplicated lines/blocks/files, denominator
Clone group/pairs:            ID, số fragment, vị trí
Clone type:                   Type-1/2/3/4 hoặc candidate chưa phân loại
Comparison method:            Text/token/AST/semantic
Context:                      Caller, owner, bounded context, dependencies
Semantic contract:            Input, output, errors, side effects, edge cases
Change history:               Churn, co-change, bug/incident liên quan
False positive/negative risk: Boilerplate, generated, cross-language, threshold
Decision:                     Extract / parameterize / strategy / keep / investigate
Tests:                        Expected độc lập, boundary, error, contract
Post-check:                   Same config, new clone, behavior, caller impact
Exception owner:              Người/nhóm và lý do xem xét lại
```

## Ghi nhớ

**Đọc báo cáo clone detection như một danh sách candidate cần xác minh, không phải danh sách lệnh phải refactor.** Hiểu công cụ đang so sánh text, token, AST hay hành vi; phân biệt Type-1 đến Type-4; đọc fragment, clone group, threshold, duplicated lines và density theo đúng định nghĩa của tool. Báo cáo có thể có false positive do boilerplate, test hoặc generated code, và false negative khi cùng quy tắc được viết khác cú pháp, khác ngôn ngữ hoặc nằm ngoài phạm vi quét. Trước khi gộp, hãy xác minh **ngữ nghĩa, owner, lý do thay đổi, caller, side effects và test**. Dùng metric để ưu tiên clone có churn, change amplification hoặc defect history cao; giữ code riêng khi contract khác nhau. Kết quả tốt là **giảm các bản sao của cùng một quyết định mà không tạo coupling sai**, không phải đạt con số duplication bằng không.
