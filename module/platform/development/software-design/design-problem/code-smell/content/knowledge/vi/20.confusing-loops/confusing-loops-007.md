# Đánh giá chi phí cấp phát và thay đổi cách duyệt dữ liệu

## Mục tiêu bài học

Trong chương **Vòng lặp khó hiểu (Confusing Loops)**, một refactoring thường được đề xuất là thay `for` hoặc `while` bằng các phép biến đổi có tên như `filter`, `map`, `reduce`; hoặc thực hiện chiều ngược lại, gộp nhiều lượt duyệt thành một vòng lặp. Cách nào cũng có thể làm mã rõ hơn, nhưng chúng **không luôn tương đương về hiệu năng, bộ nhớ hoặc hành vi**.

Ví dụ, ba thao tác `filter → map → reduce` trên một mảng có thể tạo ra hai mảng trung gian, trong khi một vòng `for...of` có thể tính kết quả trong một lượt duyệt. Đổi lại, vòng lặp gộp quá nhiều trách nhiệm có thể khó đọc hơn và dễ vô tình đổi thứ tự xử lý, điểm dừng hoặc tác dụng phụ. Với dữ liệu nhỏ, chi phí cấp phát có thể không đáng kể; với tập dữ liệu lớn hoặc luồng xử lý thường xuyên, nó có thể tạo áp lực lên bộ thu gom rác (GC).

Bài học này tập trung vào **đánh giá chi phí cấp phát và thay đổi cách duyệt dữ liệu**. Đây là một kỹ năng trong việc nhận diện những code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** và đặc biệt là các vòng lặp khó hiểu. Ta sẽ dùng **ngữ cảnh, test, phân tích độ phức tạp, đo đạc và bằng chứng về hành vi** để quyết định refactoring phù hợp, thay vì mặc định “functional luôn tốt hơn” hay “một vòng lặp luôn nhanh hơn”.

Sau bài học, bạn có thể:

- Phân biệt **số lượt duyệt**, **đối tượng/mảng được cấp phát**, **bộ nhớ đỉnh**, **chi phí GC** và **độ phức tạp thuật toán**.
- Nhận diện vòng lặp khó hiểu: nhiều vòng lồng nhau, biến cờ khó theo dõi, sửa collection khi duyệt, điều kiện dừng mơ hồ hoặc chuỗi biến đổi tạo dữ liệu trung gian không cần thiết.
- Chuyển một pipeline `filter/map/reduce` thành một lượt duyệt **khi có lợi và vẫn giữ nguyên hợp đồng**.
- Nhận ra khi một cách duyệt mới làm đổi **thứ tự, số lượng, tính duy nhất, đối tượng tham chiếu, hành vi lỗi, tác dụng phụ hoặc khả năng dừng sớm**.
- So sánh **duyệt nhiều lần**, **duyệt một lần**, **Map/Set**, **generator**, **iterator**, **streaming** và **truy vấn đẩy xuống nguồn dữ liệu**.
- Thiết kế characterization test, test biên và benchmark có kiểm soát trước khi tối ưu.
- Trình bày một quyết định dựa trên rủi ro bảo trì và hiệu năng, không dựa vào khẩu hiệu hoặc benchmark không đại diện.

## 1. Vòng lặp khó hiểu không chỉ là vấn đề cú pháp

Một vòng lặp có thể gây khó hiểu vì:

1. **Không rõ mục đích:** biến `i`, `j` và nhiều accumulator không cho biết kết quả đang được xây dựng.
2. **Thứ tự thay đổi trạng thái khó theo dõi:** dữ liệu đầu vào bị sửa trong lúc duyệt.
3. **Nhiều trách nhiệm lẫn vào nhau:** lọc, xác thực, tính tiền, ghi log và gửi thông báo cùng trong một vòng.
4. **Nhiều lượt duyệt vô thức:** cùng một collection được duyệt lại để làm những công việc có thể thực hiện cùng lúc.
5. **Tối ưu hóa quá sớm:** một vòng lớn gộp tất cả phép tính làm code khó đọc, dù số bản ghi rất nhỏ.
6. **Chi phí cấp phát bị che:** mỗi phép `map` hoặc `filter` tạo một collection mới với dữ liệu trung gian.
7. **Thay đổi ngữ nghĩa khi refactor:** bỏ qua việc `some` dừng sớm, `sort` sửa mảng gốc hoặc `Set` loại bỏ phần tử trùng.

Điều quan trọng là **phân biệt readability smell với performance issue**. Một pipeline dễ đọc có thể dùng bộ nhớ hợp lý và không có vấn đề thực tế; một vòng `for` duy nhất có thể chậm do gọi database cho từng phần tử. Số dòng ít hoặc số vòng lặp ít không đủ để kết luận chất lượng.

### Ba câu hỏi cần trả lời trước khi thay đổi

- **Hợp đồng hành vi là gì?** Kết quả gồm những phần tử nào, theo thứ tự nào, có giữ phần tử trùng không, khi nào được lỗi hoặc dừng?
- **Chi phí đang ở đâu?** CPU, số lần cấp phát, heap đỉnh, truy vấn I/O, độ trễ mạng hay áp lực GC?
- **Thay đổi nào có thể kiểm chứng?** Có benchmark đại diện và test bảo vệ mọi hành vi có liên quan không?

## 2. Hiểu “chi phí cấp phát” đúng nghĩa

**Allocation** là việc tạo không gian lưu dữ liệu mới, ví dụ mảng từ `filter`, mảng từ `map`, object kết quả, `Map`, `Set`, closure hoặc các cấu trúc nội bộ. Nhưng không phải mọi allocation đều xấu và không thể suy chính xác số byte chỉ từ số dòng code.

Trong JavaScript/TypeScript, ví dụ:

```ts
const eligible = enrollments.filter(isEligible);
const amounts = eligible.map(item => item.paidAmountVnd);
const total = amounts.reduce((sum, amount) => sum + amount, 0);
```

Về ngữ nghĩa API:

- `filter` tạo **một mảng kết quả mới**.
- `map` tạo **một mảng kết quả mới**.
- `reduce` tính một giá trị tổng hợp, **không tạo mảng kết quả**.
- Callback có thể được gọi nhiều lần; engine có thể tối ưu chi phí thực thi, nhưng không nên dựa vào giả định rằng mọi allocation sẽ biến mất.

Nếu mảng đầu vào có `n` phần tử và `k` phần tử qua bộ lọc, hai mảng trung gian có kích thước lần lượt liên quan đến `k`. Chúng có thể được giải phóng sau khi không còn tham chiếu, nhưng trong lúc chạy vẫn gây áp lực bộ nhớ và GC.

### Phân biệt các khái niệm

| Khái niệm | Câu hỏi | Điều dễ nhầm |
| --- | --- | --- |
| **Số lượt duyệt** | Đọc qua bao nhiêu phần tử, bao nhiêu lần? | Nhiều lượt duyệt không tự động có Big-O khác |
| **Allocation count** | Tạo bao nhiêu mảng/object/cấu trúc mới? | Số object không suy ra trực tiếp số byte |
| **Peak memory** | Ở thời điểm đỉnh, bao nhiêu dữ liệu còn sống? | Bộ nhớ đỉnh khác tổng allocation trong cả lượt chạy |
| **Garbage collection** | Dữ liệu ngắn hạn tạo áp lực dọn dẹp thế nào? | Thời gian GC phụ thuộc runtime và workload |
| **Time complexity** | Chi phí tăng theo `n` thế nào? | Cùng `O(n)` có thể có hệ số hằng rất khác |
| **I/O cost** | Có bao nhiêu lần đọc DB/API/file? | Một vòng `for` với 1.000 truy vấn có thể tệ hơn vài lượt quét bộ nhớ |
| **Latency/throughput** | Mất bao lâu cho một yêu cầu, xử lý được bao nhiêu yêu cầu? | Benchmark micro không luôn phản ánh sản xuất |

Một phép `map` tạo một mảng đầu ra **cần được trả về** có thể hoàn toàn hợp lý. Việc cố tránh mảng đó bằng mutation chung có thể làm thay đổi API và gây lỗi khó kiểm soát hơn.

## 3. Ví dụ xuyên suốt: tóm tắt doanh thu ghi danh theo khóa học

Giả sử một nền tảng học trực tuyến cần tạo bản tóm tắt các ghi danh đã được xác nhận cho một khóa học.

Quy tắc minh họa:

1. Chỉ tính bản ghi có `courseId` trùng khóa học yêu cầu.
2. Chỉ tính `status === "CONFIRMED"`.
3. Không tính bản ghi đánh dấu `isTestEnrollment === true`.
4. Trả số bản ghi, tổng số tiền đã thanh toán và **danh sách ID theo đúng thứ tự xuất hiện** trong mảng đầu vào.
5. Nếu không có bản ghi hợp lệ, trả số lượng và tổng là 0, danh sách ID rỗng.
6. Tiền ở đây là **VND nguyên đã được xác thực**, và tổng không vượt giới hạn số nguyên an toàn trong miền đầu vào được hỗ trợ.

Đây là hợp đồng **ví dụ**, không phải hướng dẫn tính doanh thu kế toán thực tế. Trong hệ thống thật, số tiền thực thu có thể phụ thuộc hoàn tiền, thời điểm chốt giao dịch, loại tiền, version chính sách và ghi nhận kế toán.

### 3.1. Kiểu dữ liệu

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type Enrollment = Readonly<{
  id: string;
  courseId: string;
  status: EnrollmentStatus;
  isTestEnrollment: boolean;
  paidAmountVnd: number;
}>;

type RevenueSummary = Readonly<{
  count: number;
  totalVnd: number;
  enrollmentIds: readonly string[];
}>;

function isRelevantEnrollment(
  item: Enrollment,
  courseId: string
): boolean {
  return item.courseId === courseId
    && item.status === "CONFIRMED"
    && !item.isTestEnrollment;
}
```

Hàm `isRelevantEnrollment` có tên theo một quy tắc và không có I/O; ta có thể dùng nó cho cả hai phiên bản để tránh đưa lỗi logic khác nhau vào phép so sánh. Đầu vào được giả định là một mảng **dense**, không có lỗ (sparse array). Nếu domain cho phép sparse array, cần kiểm hành vi các phép duyệt trước khi thay.

### 3.2. Cách viết bằng pipeline

```ts
function summarizeRevenuePipeline(
  items: readonly Enrollment[],
  courseId: string
): RevenueSummary {
  const relevant = items.filter(
    item => isRelevantEnrollment(item, courseId)
  );

  const paidAmounts = relevant.map(
    item => item.paidAmountVnd
  );

  const totalVnd = paidAmounts.reduce(
    (sum, amount) => sum + amount,
    0
  );

  const enrollmentIds = relevant.map(item => item.id);

  return {
    count: relevant.length,
    totalVnd,
    enrollmentIds
  };
}
```

Cách này khá rõ: **lọc → lấy tiền → tính tổng → lấy ID**. Đổi lại, nó tạo:

- Mảng `relevant` gồm các bản ghi được chọn.
- Mảng `paidAmounts` chứa những số tiền tương ứng.
- Mảng `enrollmentIds` là **đầu ra cần trả về**, không phải allocation thừa nếu hợp đồng yêu cầu danh sách.

Mảng trung gian `relevant` và `paidAmounts` có thể được loại bỏ. Nhưng **đầu ra `enrollmentIds` vẫn phải tồn tại** nếu API trả danh sách ID.

### 3.3. Một lượt duyệt với accumulator cục bộ

```ts
function summarizeRevenueOnePass(
  items: readonly Enrollment[],
  courseId: string
): RevenueSummary {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for (const item of items) {
    if (!isRelevantEnrollment(item, courseId)) {
      continue;
    }

    count += 1;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

Với những giả định ở mục 3, hai hàm tạo **cùng kết quả và cùng thứ tự ID**. Phiên bản một lượt duyệt loại hai mảng trung gian. Về mặt ý nghĩa, mỗi bản ghi được xét một lần, và mỗi bản ghi hợp lệ được dùng để cập nhật cả tổng lẫn danh sách.

**Điều không nên khẳng định:** phiên bản một lượt luôn nhanh hơn trên mọi JavaScript engine, mọi kích thước mảng và mọi workload. Cần đo với tập dữ liệu đại diện, vì compiler, JIT, tối ưu hóa nội bộ, GC và các chi tiết bộ nhớ có thể tác động đến kết quả.

## 4. So sánh chi phí mà không đoán số byte

Gọi:

- `n` là số bản ghi đầu vào.
- `k` là số bản ghi qua bộ lọc (`0 <= k <= n`).
- `s` là kích thước bộ nhớ cho một tham chiếu/phần tử ở runtime cụ thể, không giả định là một số byte cố định.

### 4.1. Ước lượng độ phức tạp

| Phương án | Lượt duyệt ở mức API | Thời gian tiệm cận | Dữ liệu mới ngoài input |
| --- | --- | --- | --- |
| Pipeline | `filter` trên `n`; hai `map` và một `reduce` trên `k` | `O(n + k) = O(n)` | `relevant` ~ `k`, `paidAmounts` ~ `k`, output IDs ~ `k` |
| One pass | Một `for...of` trên `n` | `O(n)` | Output IDs ~ `k` |
| Chỉ tổng, không trả ID | Có thể dùng `reduce` hoặc một `for` | `O(n)` | `O(1)` trạng thái tích lũy nếu không tạo collection |
| Generator + tiêu thụ ngay | Duyệt nguồn theo yêu cầu | Thường `O(n)` | Có thể tránh mảng trung gian, tùy consumer |

**Cả pipeline và one pass đều là `O(n)` theo thời gian**. Khác biệt chủ yếu là số lượt quét phần đã lọc và các cấu trúc trung gian. Nếu API **bắt buộc trả `k` ID**, cả hai vẫn cần ít nhất bộ nhớ tương ứng với đầu ra ấy.

### 4.2. Sơ đồ dữ liệu

```mermaid
flowchart TD
    A["Input: n Enrollment"] --> F["filter → mảng relevant (k)"]
    F --> M["map paidAmount → mảng k số"]
    M --> R["reduce → totalVnd"]
    F --> I["map ID → mảng output (k)"]
    R --> O["RevenueSummary"]
    I --> O
```

```mermaid
flowchart TD
    A["Input: n Enrollment"] --> LOOP["for...of: xét từng item"]
    LOOP --> C["count + totalVnd"]
    LOOP --> IDS["push ID hợp lệ → output"]
    C --> O["RevenueSummary"]
    IDS --> O
```

Hai sơ đồ giúp thấy **mảng nào chỉ phục vụ phép tính** và **mảng nào là một phần hợp đồng trả về**. Đây là phân tích sơ bộ; bộ nhớ thực tế còn có overhead của mảng, callback, runtime và dữ liệu nguồn.

## 5. Tối ưu có điều kiện: khi nào việc gộp lượt duyệt đáng giá?

Có thể cân nhắc một lượt duyệt khi:

- Tập dữ liệu lớn, được xử lý thường xuyên hoặc pipeline tạo nhiều mảng trung gian có kích thước lớn.
- Profiling cho thấy allocation, GC hoặc thời gian duyệt collection thực sự là điểm nóng.
- Những phép tổng hợp **phụ thuộc cùng điều kiện lọc** và có thể tính cùng lúc mà không làm logic khó hiểu.
- Hợp đồng đầu ra rõ ràng, các phép tính không có tác dụng phụ quan trọng hoặc đã được bảo vệ.
- Việc gộp giúp **giảm sự trùng lặp**, không chỉ giảm số dòng.

Có thể giữ pipeline khi:

- Dữ liệu nhỏ hoặc tần suất thấp, chi phí chưa đáng kể.
- Các bước biểu diễn **những biến đổi nghiệp vụ có tên và độc lập**, dễ test, debug hoặc tái sử dụng.
- Dữ liệu trung gian **cần dùng ở nơi khác**, không thật sự là thừa.
- Gộp làm tăng quá nhiều accumulator, cờ điều khiển và các nhánh khó theo dõi.
- Thay đổi cách duyệt có nguy cơ phá hợp đồng nhưng không có bằng chứng về vấn đề hiệu năng.

Một pipeline:

```ts
const visibleCourses = courses
  .filter(isPublished)
  .map(toCatalogCard);
```

có thể rất phù hợp khi chỉ hiển thị vài chục khóa học. Việc thay nó bằng một vòng dài với nhiều thao tác mutation **không tự động cải thiện khả năng bảo trì**.

## 6. “Một vòng lặp” không bảo đảm thời gian tốt hơn

Hãy xem một đoạn mã trông như một lượt duyệt:

```ts
for (const enrollment of enrollments) {
  const course = await repository.loadCourse(
    enrollment.courseId
  );
  // ... tính toán trên course ...
}
```

Đây là **một vòng `for`**, nhưng có thể thực hiện **n lần truy vấn I/O**, thường gọi là dạng vấn đề N+1 khi có truy vấn trước đó. Nếu mỗi thao tác mất độ trễ mạng hoặc DB, việc tránh một mảng trung gian không bù nổi chi phí này.

Các câu hỏi đúng lúc này:

- Có thể tải dữ liệu **theo lô (batch)** hay join tại nguồn không?
- Có lặp truy vấn cùng một `courseId` không?
- Có cần giới hạn concurrency để không làm quá tải DB không?
- Có thể dùng projection chỉ trả những field thực sự cần không?
- Cần giữ thứ tự kết quả khi xử lý song song không?
- Có yêu cầu consistency/transaction khiến batching thay đổi hành vi không?

**Tối ưu thuật toán/I/O thường quan trọng hơn thay đổi cú pháp vòng lặp.** Đừng coi “dùng `for...of`” là một chiến lược tối ưu toàn diện.

## 7. Vòng lặp lồng nhau: chi phí tăng theo kích thước hai tập

Một vòng lặp khó hiểu khác thường đến từ việc với mỗi khóa học lại quét toàn bộ ghi danh.

### 7.1. Cách dễ xuất hiện khi code nhỏ dần phình to

```ts
function confirmedRevenuePerCourseSlow(
  courseIds: readonly string[],
  enrollments: readonly Enrollment[]
): number[] {
  return courseIds.map(courseId => {
    return enrollments
      .filter(item => isRelevantEnrollment(item, courseId))
      .reduce((sum, item) => sum + item.paidAmountVnd, 0);
  });
}
```

Nếu có `m` khóa học và `n` ghi danh, ta quét dữ liệu `n` khoảng `m` lần, nên thời gian tiệm cận khoảng **`O(m × n)`**. Đồng thời, mỗi lượt `filter` tạo mảng trung gian cho khóa học đó.

Với `m` và `n` nhỏ, phương án này vẫn có thể dễ đọc và đủ nhanh. Nhưng khi hai tập tăng, chi phí có thể trở thành điểm nóng.

### 7.2. Gom nhóm bằng `Map` trong một lượt

```ts
function confirmedRevenuePerCourse(
  courseIds: readonly string[],
  enrollments: readonly Enrollment[]
): number[] {
  const totalsByCourse = new Map<string, number>();

  for (const item of enrollments) {
    if (item.status !== "CONFIRMED"
        || item.isTestEnrollment) {
      continue;
    }

    const previous = totalsByCourse.get(item.courseId) ?? 0;
    totalsByCourse.set(
      item.courseId,
      previous + item.paidAmountVnd
    );
  }

  // Giữ thứ tự courseIds và cả ID trùng lặp trong đầu ra.
  return courseIds.map(
    courseId => totalsByCourse.get(courseId) ?? 0
  );
}
```

Với đặc tính truy cập khóa của `Map` có chi phí trung bình gần hằng số trong nhiều workload, cách này thường được phân tích là **`O(n + m)` trung bình** về thời gian, và cần thêm bộ nhớ tương ứng số `u` mã khóa học xuất hiện trong các bản ghi hợp lệ.

### 7.3. Đánh đổi cần nói rõ

| Phương án | Thời gian tiệm cận | Bộ nhớ bổ sung | Điểm cần giữ |
| --- | --- | --- | --- |
| Quét `n` bản ghi cho mỗi `m` khóa | `O(mn)` | Mảng lọc tạm | Thứ tự kết quả theo `courseIds` |
| `Map` tổng hợp một lần | Trung bình `O(n + m)` | `O(u)` cho Map + đầu ra `O(m)` | Thứ tự và số lượng phần tử đầu ra theo `courseIds` |

Cách dùng `Map` **đánh đổi bộ nhớ để giảm số lượt quét**. Nếu `m = 1` hoặc số khóa học cần tổng hợp rất ít, quét trực tiếp có thể đơn giản hơn và không phải tạo Map. Với dữ liệu cực lớn, đẩy `GROUP BY` xuống DB hoặc streaming aggregation có thể phù hợp hơn.

**Quan trọng:** `courseIds` có thể chứa mã lặp. Phiên bản trên vẫn trả một phần tử cho **mỗi** phần tử đầu vào, kể cả mã trùng, đúng như `map` ban đầu. Nếu chuyển sang lặp trực tiếp các key của Map rồi trả danh sách, bạn sẽ **đổi số lượng và thứ tự** kết quả.

## 8. Đừng đổi thứ tự, số lượng hoặc tính duy nhất một cách vô ý

Khi đổi cách duyệt, các thay đổi nhỏ có thể phá hợp đồng dù các test “tổng tiền” vẫn đạt.

### Thứ tự

```ts
const ids = enrollments
  .filter(item => item.status === "CONFIRMED")
  .map(item => item.id);
```

Theo thứ tự duyệt của mảng dense, `filter` và `map` giữ **thứ tự tương đối** các phần tử được chọn.

Nếu chuyển sang một Map rồi xuất key, thứ tự có thể theo **lần xuất hiện đầu tiên của key**, khác với thứ tự đầy đủ của các bản ghi. Nếu sắp xếp theo `paidAmountVnd`, lại là một thứ tự khác. Phải xác định thứ tự nào là **hợp đồng quan sát được**.

### Phần tử trùng

```ts
const ids = ["E-1", "E-1", "E-2"];
const uniqueIds = [...new Set(ids)];
```

`uniqueIds` có hai phần tử thay vì ba. Nếu đang đếm **số lần ghi danh**, tự động dùng `Set` có thể làm sai nghiệp vụ. Chỉ loại trùng nếu hợp đồng yêu cầu **tập định danh duy nhất**, và cần xử lý các bản ghi trùng thế nào một cách rõ ràng.

### Mutation

```ts
function sortInPlace(enrollments: Enrollment[]): Enrollment[] {
  return enrollments.sort(
    (a, b) => a.paidAmountVnd - b.paidAmountVnd
  );
}
```

`sort` **sửa mảng gốc**. Nếu các thành phần khác còn giữ tham chiếu tới `enrollments`, chúng sẽ thấy thứ tự mới.

Khi cần tránh mutation:

```ts
function sortWithoutMutating(
  enrollments: readonly Enrollment[]
): Enrollment[] {
  return [...enrollments].sort(
    (a, b) => a.paidAmountVnd - b.paidAmountVnd
  );
}
```

Bản sao này **cấp phát thêm một mảng**, nhưng bảo vệ hợp đồng không sửa đầu vào. Nếu performance quan trọng, phải đo cả chi phí cấp phát lẫn tác dụng phụ; không hy sinh immutability chỉ vì muốn giảm allocation.

### Object identity

Nếu bản cũ trả chính các `Enrollment` gốc còn bản mới trả object được `map` tạo lại, kết quả có thể bằng nhau về giá trị nhưng **khác tham chiếu**. Nếu caller dựa vào identity, memoization, cache hoặc cơ chế quản lý state, refactoring có thể đổi hành vi.

**Test phải phản ánh hợp đồng:** deep equality có thể đủ cho DTO bất biến, nhưng không đủ nếu identity/mutation là phần hợp đồng thật.

## 9. Những chi tiết JavaScript/TypeScript dễ gây sai khi đổi traversal

### 9.1. Sparse arrays

Một mảng có thể chứa **lỗ**:

```ts
const values = new Array<number>(3);
values[1] = 10;
```

Các method mảng như `filter` và `map` **không gọi callback tại những index rỗng**. Trong khi đó, `for...of` khi duyệt Array có thể cho ra `undefined` tại các lỗ ấy. Nếu code mới giả định mọi phần tử đều là object, nó có thể lỗi:

```ts
for (const item of values) {
  // item có thể là undefined ở các lỗ.
}
```

Với dữ liệu domain, nên xác định đầu vào là **mảng dense đã kiểm tra**. Nếu không, phải giữ ngữ nghĩa duyệt lỗ, dùng vòng index với kiểm tra thuộc tính hoặc xử lý `undefined` phù hợp. TypeScript khai báo `number[]` không bảo đảm dữ liệu runtime không có lỗ.

### 9.2. `reduce` không có initial value

```ts
const sum = amounts.reduce((a, b) => a + b);
```

Nếu `amounts` rỗng, lời gọi trên **ném lỗi**. Khi tổng hợp, dùng giá trị khởi đầu có nghĩa:

```ts
const sum = amounts.reduce((a, b) => a + b, 0);
```

Đổi từ một hàm cũ có lỗi khi rỗng sang hàm trả 0 là **thay đổi hành vi** nếu hợp đồng thật đã dựa vào lỗi. Đối chiếu với yêu cầu nghiệp vụ, không chỉ sửa để test xanh.

### 9.3. `forEach` không hỗ trợ `break` như vòng `for`

Nếu cần dừng ở phần tử đầu tiên thỏa điều kiện, `find`, `some` hoặc `for...of` có `break` là ứng viên rõ ràng. Dùng `forEach` rồi `return` trong callback **không dừng toàn bộ lượt duyệt**.

### 9.4. Callback có side effect

```ts
const results = items.map(item => {
  auditLogger.record(item.id);
  return transform(item);
});
```

Nếu chuyển sang lazy iterator, thứ tự hoặc **thời điểm ghi audit** có thể đổi: callback không nhất thiết chạy khi tạo iterator, mà chạy khi tiêu thụ nó. Nếu caller không tiêu thụ toàn bộ, số lần side effect cũng có thể khác.

### 9.5. Getter và Proxy

Đọc `item.paidAmountVnd` không luôn là một phép đọc dữ liệu thuần túy nếu thuộc tính được cài bằng getter hoặc Proxy. Gộp hai lần đọc thành một hoặc đổi thứ tự truy cập có thể đổi hiệu ứng hoặc kết quả. Với domain record đơn giản, ta có thể xác nhận field là dữ liệu đã được chụp; nếu chưa, cần characterization test.

## 10. Dừng sớm có thể quan trọng hơn giảm một mảng

Một pipeline như:

```ts
const matches = enrollments.filter(isLateEnrollment);
const hasLateEnrollment = matches.length > 0;
```

duyệt qua **toàn bộ** mảng và tạo danh sách các phần tử phù hợp, dù chỉ cần biết **có ít nhất một phần tử**. Có thể dùng:

```ts
const hasLateEnrollment = enrollments.some(isLateEnrollment);
```

`some` **dừng sớm** khi gặp phần tử đầu tiên thỏa điều kiện và không tạo mảng kết quả.

Tương tự:

| Nhu cầu | Thường nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Có ít nhất một phần tử hợp lệ? | `some(predicate)` | Dừng ngay khi có kết quả `true` |
| Tất cả phần tử hợp lệ? | `every(predicate)` | Dừng ngay khi có `false` |
| Lấy phần tử đầu tiên hợp lệ? | `find(predicate)` | Trả item hoặc `undefined`; kiểm hợp đồng |
| Lấy index đầu tiên? | `findIndex(predicate)` | Trả `-1` khi không thấy |
| Lấy **tất cả** phần tử hợp lệ | `filter(predicate)` | Cần collection đầu ra |
| Tính tổng/đếm | `reduce` hoặc `for...of` | Chú ý giá trị khởi đầu và readability |

**Đừng tự tối ưu dừng sớm nếu mọi phần tử cần được xử lý vì audit hoặc tác dụng phụ bắt buộc.** Khi logic có side effect, việc dừng sớm có thể thay đổi số lần chúng được thực hiện.

## 11. Lazy iteration và generator: không tạo trung gian, nhưng có đánh đổi

Nếu dữ liệu có thể cung cấp dưới dạng `Iterable<Enrollment>`, có thể lọc lazily:

```ts
function* relevantEnrollments(
  source: Iterable<Enrollment>,
  courseId: string
): IterableIterator<Enrollment> {
  for (const item of source) {
    if (isRelevantEnrollment(item, courseId)) {
      yield item;
    }
  }
}

function summarizeFromIterable(
  source: Iterable<Enrollment>,
  courseId: string
): RevenueSummary {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for (const item of relevantEnrollments(source, courseId)) {
    count++;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

Generator **không tạo sẵn mảng lọc**. Nó đưa từng item hợp lệ cho consumer khi consumer yêu cầu. Có thể dùng ích lợi này khi dữ liệu được lấy theo trang hoặc nguồn vốn đã iterable.

### Những điều phải cân nhắc

- **Lazy execution:** code trong generator chạy khi iterator được tiêu thụ, không phải khi gọi hàm tạo generator.
- **Một lần hay nhiều lần:** một số nguồn là **one-shot iterator**; duyệt lại không thể giả định cho kết quả tương tự.
- **Thời điểm lỗi:** lỗi khi đọc nguồn hoặc transform có thể xuất hiện **muộn hơn**.
- **Side effect:** nếu consumer dừng sớm, những phần tử sau không được xử lý.
- **Overhead mỗi phần tử:** generator/iterator có chi phí điều phối; không thể khẳng định luôn nhanh hơn vòng đơn giản trên mảng.
- **Nguồn dữ liệu đang thay đổi:** duyệt lazily có thể thấy dữ liệu mới nếu nguồn mutable; snapshot mảng cũ có thể khác.

Nếu source đã là mảng trong bộ nhớ và đầu ra phải là danh sách tất cả ID, generator có thể **không đem lại lợi ích thực tế** so với `for...of` trực tiếp. Đừng thêm một tầng abstraction chỉ vì muốn “stream hóa” mọi collection.

## 12. Streaming và async iteration: quan tâm bộ nhớ đỉnh, backpressure

Khi xử lý dữ liệu lớn từ file, database cursor hoặc message stream, vấn đề thường không còn là một mảng `filter`, mà là **có nạp toàn bộ dữ liệu vào RAM hay không**.

### Minh họa async iterable

```ts
async function summarizeStream(
  source: AsyncIterable<Enrollment>,
  courseId: string
): Promise<RevenueSummary> {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for await (const item of source) {
    if (!isRelevantEnrollment(item, courseId)) {
      continue;
    }

    count++;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

Cách này không buộc source phải cung cấp toàn bộ một mảng ngay lập tức. Tuy nhiên, vì vẫn trả `enrollmentIds`, bộ nhớ cho output **tăng theo số bản ghi phù hợp**. Streaming chỉ giúp tránh **materialize dữ liệu đầu vào và các collection trung gian**, không tự biến mọi phép tổng hợp thành `O(1)` bộ nhớ.

Nếu API chỉ cần số lượng và tổng:

```ts
async function summarizeNumbersOnly(
  source: AsyncIterable<Enrollment>,
  courseId: string
): Promise<{ count: number; totalVnd: number }> {
  let count = 0;
  let totalVnd = 0;

  for await (const item of source) {
    if (!isRelevantEnrollment(item, courseId)) continue;
    count++;
    totalVnd += item.paidAmountVnd;
  }

  return { count, totalVnd };
}
```

Bộ nhớ trạng thái tổng hợp trong ví dụ là **`O(1)`** ngoài dữ liệu do source giữ, với điều kiện source thực sự phát từng phần tử và không tự buffer toàn bộ.

### Backpressure và điều kiện sản xuất

`for await...of` có thể hỗ trợ nhịp tiêu thụ tuần tự, nhưng **không tự bảo đảm mọi nguồn đã triển khai backpressure đúng**. Một producer có thể tiếp tục buffer dữ liệu trong bộ nhớ nếu không phối hợp với consumer. Cần kiểm:

- Nguồn cung cấp dữ liệu: cursor, stream, iterator hay một mảng giả dạng stream?
- Có giới hạn batch/buffer, timeout và cách đóng tài nguyên khi lỗi không?
- Cần giữ thứ tự hay có thể xử lý song song?
- Nếu consumer chậm, producer có tạm dừng hoặc giảm tốc không?
- Khi hủy request, iterator/connection có được cleanup không?
- Có cơ chế retry, transaction hoặc checkpoint làm một bản ghi được xử lý nhiều lần không?

**Streaming là một thay đổi kiến trúc có thể ảnh hưởng lỗi, thứ tự và lifecycle**, không chỉ là thay `map` bằng `for await`.

## 13. Thay thứ tự phép biến đổi có thể làm thay đổi kết quả

Một lỗi khi refactor là cho rằng có thể đổi chỗ `filter`, `map` và `reduce` tùy ý.

### 13.1. `filter` trước và sau `map` không luôn tương đương

```ts
const eligibleIds = enrollments
  .filter(item => item.status === "CONFIRMED")
  .map(item => item.id);
```

Nếu đổi thành:

```ts
const ids = enrollments.map(item => item.id);
// Không còn status để filter theo cách ban đầu.
```

bạn đã **mất thông tin cần lọc**. Muốn lọc sau biến đổi phải giữ đủ dữ liệu, có thể lại tạo object trung gian lớn hơn.

### 13.2. `reduce` và thứ tự cộng số

Với số thực dấu phẩy động, phép cộng không luôn kết hợp chính xác:

\[
(a+b)+c \ne a+(b+c)
\]

trong mọi trường hợp IEEE-754. Nếu đổi thứ tự duyệt hoặc dùng reduce song song, kết quả tổng có thể khác ở những số thực nhất định.

Ví dụ học phí dùng **số nguyên VND** giúp giảm một số rủi ro, nhưng vẫn cần bảo vệ `Number.isSafeInteger` và tổng không vượt miền chính xác của JavaScript. Đối với hệ thống tiền tệ thực tế, cần xác nhận cách biểu diễn, rounding và khả năng dùng `bigint`/decimal phù hợp; **không tự đổi kiểu số trong refactoring vòng lặp**.

### 13.3. Side effect và thứ tự xử lý

Nếu vòng ban đầu:

```ts
for (const item of enrollments) {
  await audit.write(item.id);
  await notify.send(item.id);
}
```

thì thứ tự quan sát là **audit rồi notify cho từng item**. Đổi thành:

```ts
await Promise.all(
  enrollments.map(async item => {
    await audit.write(item.id);
    await notify.send(item.id);
  })
);
```

có thể chạy nhiều item **đồng thời**, thay đổi thứ tự giữa các item và tạo tải đột biến; còn có khác biệt về lỗi một phần, retry và hủy xử lý. Đó không phải refactoring thuần túy về cách duyệt.

Một pipeline với `Promise.all` cũng có thể tạo mảng Promise lớn và làm số hoạt động đồng thời tăng theo số phần tử. Nếu cần concurrency, hãy xác định **giới hạn, idempotency, thứ tự, rate limit và contract** trước khi thay.

## 14. Không sửa collection trong khi đang duyệt nếu chưa hiểu hợp đồng

Một ví dụ dễ sai:

```ts
for (let i = 0; i < enrollments.length; i++) {
  if (enrollments[i].status === "CANCELLED") {
    enrollments.splice(i, 1);
  }
}
```

Sau khi `splice(i, 1)`, các phần tử phía sau dịch sang trái. Nhưng vòng vẫn tăng `i`, vì vậy **phần tử vừa dịch vào index i có thể bị bỏ qua**.

Có thể dùng `filter` để tạo mảng mới:

```ts
const active = enrollments.filter(
  item => item.status !== "CANCELLED"
);
```

Cách này **cấp phát mảng mới** nhưng giữ đầu vào không bị sửa. Đây có thể là lựa chọn tốt hơn vì dễ đọc và bảo vệ tính bất biến của nguồn.

Nếu **bắt buộc sửa tại chỗ** vì hợp đồng hoặc giới hạn bộ nhớ, cần một thuật toán đúng với thứ tự yêu cầu, chẳng hạn duyệt ngược hoặc kỹ thuật compact-in-place. Tuy nhiên:

- Duyệt ngược có thể thay thứ tự side effect.
- Compact-in-place làm mutation đầu vào, có thể ảnh hưởng caller khác.
- Không nên tự đổi từ input bất biến sang mutation chỉ để tránh một mảng.
- Test phải có **hai phần tử cần loại liên tiếp** để bắt lỗi bỏ sót.

**Không thể đánh giá chi phí cấp phát tách rời hợp đồng về mutation và ownership.**

## 15. Từ `O(n²)` tới `O(n)`: dùng cấu trúc dữ liệu phù hợp

Một bài toán thường gặp: xác định những học viên có ID nằm trong danh sách được duyệt.

```ts
const approved = enrollments.filter(item =>
  approvedStudentIds.includes(item.id)
);
```

Nếu `approvedStudentIds` là một mảng có `m` phần tử và `enrollments` có `n` phần tử, `includes` trên mảng có thể mất `O(m)` cho mỗi lần kiểm, nên thời gian xấu nhất là **`O(nm)`**.

Nếu danh sách duyệt được dùng nhiều lần, có thể tạo `Set`:

```ts
const approvedIdSet = new Set(approvedStudentIds);

const approved = enrollments.filter(item =>
  approvedIdSet.has(item.id)
);
```

Với lookup trung bình hiệu quả của `Set`, thời gian tổng thể thường được mô hình là **`O(n + m)` trung bình**, đổi lại **`O(m)` bộ nhớ bổ sung** cho Set.

### Có nên luôn dùng Set?

Không. Nếu `m` rất nhỏ, mảng có thể đủ nhanh và dễ hiểu. Nếu chỉ tra cứu đúng một lần, chi phí tạo Set có thể lớn hơn lợi ích. Nếu cần đếm số lần ID xuất hiện, `Set` còn làm **mất thông tin về số lượng phần tử trùng** trong danh sách nguồn.

**Cách duyệt hiệu quả thường bắt đầu bằng việc chọn cấu trúc dữ liệu phù hợp với thao tác**, không phải rút ngắn vòng lặp.

## 16. Đo hiệu năng: benchmark đúng câu hỏi

Không thể kết luận chỉ bằng “trên máy của tôi phiên bản A chạy nhanh hơn”. Một phép đo đáng tin cậy cần:

- **Đầu vào đại diện:** kích thước nhỏ/trung bình/lớn và tỷ lệ bản ghi qua filter khác nhau.
- **Cùng kết quả:** xác minh hai triển khai cho đầu ra tương đương trước khi so.
- **Cùng môi trường:** cùng Node/runtime, cấu hình build và phần cứng phù hợp.
- **Warm-up:** JIT có thể làm các lượt đầu khác những lượt sau.
- **Nhiều lần đo:** tránh suy luận từ một lượt duy nhất.
- **Phân biệt thời gian và bộ nhớ:** một phiên bản nhanh hơn có thể dùng thêm heap, hoặc ngược lại.
- **Theo dõi GC khi phù hợp:** thời gian và allocation chịu ảnh hưởng của GC, tải nền và cache.
- **Không đo lẫn I/O không kiểm soát:** với phép tính trong RAM, dùng dữ liệu đã chuẩn bị; với hệ thống thật, đo riêng cả chi phí DB/HTTP.

### 16.1. Khung benchmark minh họa bằng TypeScript trên Node.js

```ts
import { performance } from "node:perf_hooks";

type BenchResult = Readonly<{
  name: string;
  timesMs: readonly number[];
}>;

function benchmark(
  name: string,
  run: () => RevenueSummary,
  warmups = 20,
  iterations = 100
): BenchResult {
  for (let i = 0; i < warmups; i++) {
    run();
  }

  const timesMs: number[] = [];

  for (let i = 0; i < iterations; i++) {
    const start = performance.now();
    const result = run();
    const end = performance.now();

    // Tiêu thụ kết quả và kiểm một bất biến cơ bản.
    if (result.count !== result.enrollmentIds.length) {
      throw new Error("INVALID_BENCH_RESULT");
    }

    timesMs.push(end - start);
  }

  return { name, timesMs };
}
```

Ví dụ cách gọi (giả định `sampleEnrollments` đã được tạo một lần từ dữ liệu kiểm thử):

```ts
const pipelineResult = benchmark(
  "pipeline",
  () => summarizeRevenuePipeline(sampleEnrollments, "C-1")
);

const onePassResult = benchmark(
  "one-pass",
  () => summarizeRevenueOnePass(sampleEnrollments, "C-1")
);
```

**Đây là khung đo minh họa, chưa phải benchmark đủ chặt để quyết định sản xuất.** Với workload rất ngắn, chi phí `performance.now()` và cách phân bổ mẫu có thể làm nhiễu kết quả. Ngoài ra, bản đo có thể khác giữa các lượt vì GC, compilation, CPU frequency và trạng thái heap. Trong thử nghiệm thực tế, nên dùng công cụ benchmark/profiler chuyên dụng hoặc thiết kế đo đủ dài, kiểm soát kết quả và chạy ở cấu hình gần production.

### 16.2. Đừng chỉ nhìn số trung bình

Nên xem **median**, phân bố độ trễ, độ lệch giữa các lần chạy, tổng allocation/GC nếu có và hiệu năng ở các kích thước/tỷ lệ chọn khác nhau. Với API quan trọng, **độ trễ đuôi** có thể đáng quan tâm hơn thời gian trung bình.

Không đưa ra một con số “được cải thiện 30%” nếu chưa có phép đo thật, mô tả môi trường và tập dữ liệu.

### 16.3. Đo memory đúng cách

Trong Node.js, `process.memoryUsage()` cung cấp các chỉ số như `heapUsed`, nhưng chênh lệch trước/sau một lời gọi **không bằng tổng byte đã cấp phát**. GC có thể chạy giữa hai lần đọc; bộ nhớ vẫn còn giữ trong heap dù object tạm đã hết được tham chiếu. Để so allocation cụ thể, nên dùng heap/CPU profiler và công cụ theo dõi cấp phát tương ứng runtime.

Một thay đổi tạo ít object hơn **có khả năng** giảm áp lực GC, nhưng cần đo trong workload đủ đại diện mới biết mức lợi ích thực.

## 17. Điều kiện dừng, lỗi và hợp đồng cần giữ

Khi đổi cách duyệt, cần xác định rõ:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ test |
| --- | --- | --- |
| **Tập phần tử** | Đã chọn đúng các bản ghi chưa? | Bản ghi khác course, PENDING, CANCELLED, test enrollment |
| **Thứ tự** | Output theo thứ tự đầu vào hay thứ tự sort? | ID A, B, A giữ nguyên nếu yêu cầu |
| **Tính trùng lặp** | Có giữ các bản ghi trùng ID không? | Hai bản ghi cùng ID vẫn được đếm nếu hợp đồng nói vậy |
| **Tính rỗng** | Không có phần tử thì trả gì? | Count 0, total 0, IDs [] |
| **Đơn vị tiền** | Số nguyên, rounding, giới hạn tổng? | Giá trị lớn gần giới hạn an toàn |
| **Side effect** | Ghi audit/log/send khi nào, bao nhiêu lần? | Verify call count và thứ tự |
| **Lỗi** | Ném lỗi ở bước nào, còn cập nhật phần nào? | Input sai hoặc nguồn bị lỗi giữa chừng |
| **Mutation** | Có được phép sửa input không? | Input trước/sau deep-equal hoặc kiểm reference phù hợp |
| **Early exit** | Có phải duyệt hết hay dừng khi đủ kết quả? | Predicate ở đầu, giữa và cuối |
| **Asynchrony** | Promise/cursor xử lý theo thứ tự nào? | Thử lỗi và hoàn tất đảo thứ tự |
| **Lỗ trong mảng** | Sparse array có trong hợp đồng không? | Nếu có, kiểm cách xử lý index rỗng |
| **Nguồn dùng một lần** | Iterator có thể duyệt lại? | One-shot generator được tiêu thụ đúng một lần |

**Một phép tối ưu chỉ đúng khi giữ được những đặc tính được quan sát và cam kết.** Không nhất thiết kiểm mọi đặc tính ở mọi dự án, nhưng phải xác định rõ cái gì thuộc hợp đồng.

## 18. Test so sánh hai cách duyệt

### 18.1. Characterization test trước khi sửa

Với hai hàm tổng hợp ở phần 3, có thể lập một bảng dữ liệu có cả bản ghi bị loại và ID trùng:

```ts
const sample: readonly Enrollment[] = [
  {
    id: "E-1",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 100_000
  },
  {
    id: "E-2",
    courseId: "C-1",
    status: "PENDING",
    isTestEnrollment: false,
    paidAmountVnd: 80_000
  },
  {
    id: "E-3",
    courseId: "C-2",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 50_000
  },
  {
    id: "E-1",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 20_000
  },
  {
    id: "E-4",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: true,
    paidAmountVnd: 1_000_000
  }
];
```

Theo hợp đồng ví dụ, hai bản ghi ID `E-1` được đếm **riêng** vì ta đang tổng hợp các bản ghi và **không thực hiện khử trùng**. Hệ thống thật phải xác nhận liệu ID lặp là dữ liệu hợp lệ hay lỗi cần từ chối.

```ts
const expected: RevenueSummary = {
  count: 2,
  totalVnd: 120_000,
  enrollmentIds: ["E-1", "E-1"]
};

expect(summarizeRevenuePipeline(sample, "C-1"))
  .toEqual(expected);

expect(summarizeRevenueOnePass(sample, "C-1"))
  .toEqual(expected);
```

### 18.2. Test đầu vào rỗng và không có bản ghi phù hợp

```ts
expect(summarizeRevenuePipeline([], "C-1"))
  .toEqual({
    count: 0,
    totalVnd: 0,
    enrollmentIds: []
  });

expect(summarizeRevenueOnePass(sample, "NOT-FOUND"))
  .toEqual({
    count: 0,
    totalVnd: 0,
    enrollmentIds: []
  });
```

### 18.3. Differential test trên nhiều dữ liệu hợp lệ

Khi hai triển khai phải có cùng hợp đồng, có thể sinh nhiều mảng bản ghi hợp lệ và so:

```ts
// Pseudocode: testCases được tạo theo miền đầu vào đã xác nhận.
for (const testCase of testCases) {
  const original = summarizeRevenuePipeline(
    testCase.items,
    testCase.courseId
  );
  const optimized = summarizeRevenueOnePass(
    testCase.items,
    testCase.courseId
  );

  expect(optimized).toEqual(original);
}
```

**Không dùng riêng differential test làm oracle của nghiệp vụ.** Nếu bản cũ sai (ví dụ vô tình tính test enrollments), bản mới sai giống nó vẫn cho kết quả bằng nhau. Cần thêm các test kỳ vọng độc lập theo hợp đồng.

### 18.4. Test không mutation

```ts
const input = sample.map(item => ({ ...item }));
const before = input.map(item => ({ ...item }));

summarizeRevenueOnePass(input, "C-1");

expect(input).toEqual(before);
```

Đây là test dữ liệu đơn giản theo giá trị. Nếu hợp đồng cần bảo vệ **tham chiếu object** hoặc có nested mutable fields, cần kiểm phù hợp hơn. Bản tóm tắt ở đây không được sửa input.

## 19. Liên hệ với những code smell khác

| Code smell | Mối liên hệ với vòng lặp khó hiểu | Hướng kiểm chứng |
| --- | --- | --- |
| **Long Method** | Vòng lặp lớn chứa lọc, tính tổng, I/O, mutation và nhiều nhánh | Tách hàm có tên theo trách nhiệm, giữ thứ tự side effect |
| **Duplicate Code** | Nhiều nơi lặp cùng bộ lọc hoặc cách tổng hợp | Có cùng hợp đồng hay chỉ giống cú pháp? |
| **Large Class** | Một service có nhiều loại vòng lặp và state tích lũy không liên quan | Mỗi luồng có owner và vòng đời riêng không? |
| **Feature Envy** | Vòng lặp đọc sâu state của đối tượng khác để quyết định | Quy tắc thuộc policy nào, có nên chuyển method hay dùng projection? |
| **Shotgun Surgery** | Thêm một trạng thái ghi danh phải sửa bộ lọc ở nhiều vòng | Có thể đặt tên predicate và test chung không? |
| **Data Clumps** | Nhiều accumulator đi cùng nhau và được truyền giữa helper | Parameter object theo phép tính có rõ hơn không? |
| **Temporary Field** | Biến tích lũy của vòng được nâng lên field dùng chung | Có thể giữ ở local theo lời gọi không? |
| **Global Data** | Bộ tổng hợp dùng Map hoặc accumulator toàn cục mutable | Phạm vi state có đúng theo request/tenant không? |
| **Premature Generalization** | Tạo framework stream/iterator cho một mảng nhỏ | Nhu cầu và hiệu quả đo được có đủ biện minh không? |
| **Repeated Conditionals** | Cùng điều kiện lọc theo loại lặp ở nhiều vòng | Có cùng quy tắc nghiệp vụ và cần tập trung không? |

Một vòng `for` dễ đọc với biến có tên rõ và mục đích duy nhất **không phải smell chỉ vì nó là vòng lặp**. Ngược lại, chuỗi `filter/map/reduce` dài vẫn có thể khó hiểu nếu callback chứa nhiều điều kiện và side effect.

## 20. Quy trình quyết định trước khi đổi cách duyệt

```mermaid
flowchart TD
    A["Quan sát vòng lặp hoặc pipeline khó hiểu"] --> B["Ghi hợp đồng: output, thứ tự, mutation, lỗi, side effect"]
    B --> C["Ước lượng n, k, lượt duyệt, allocation và I/O"]
    C --> D{"Có bằng chứng bottleneck hoặc khó bảo trì?"}
    D -- "Chưa" --> E["Giữ cách rõ nghĩa, thêm test khi cần"]
    D -- "Có" --> F["Đề xuất thay đổi nhỏ: fuse, Map, Set, early exit, stream"]
    F --> G["So semantics bằng test biên và differential"]
    G --> H["Đo CPU, bộ nhớ, GC trên dữ liệu đại diện"]
    H --> I{"Lợi ích đáng kể và rủi ro chấp nhận được?"}
    I -- "Có" --> J["Giữ phương án mới, ghi đánh đổi"]
    I -- "Không" --> K["Quay về phương án dễ đọc hơn"]
```

Một quy trình thực hành:

1. **Mô tả vấn đề cụ thể:** pipeline tạo nhiều mảng lớn; hay vòng lặp lồng nhau quét lại dữ liệu? Tránh câu chung “code này không tối ưu”.
2. **Chốt hợp đồng quan sát được:** tập phần tử, thứ tự, multiplicity, mutation, lỗi, side effect và dữ liệu lịch sử nếu có.
3. **Xác định kích thước và tần suất:** mỗi lần vài chục phần tử hay hàng triệu? Một lần mỗi ngày hay trên mọi request?
4. **Phân tích chi phí sơ bộ:** `O(n)`, `O(nm)`, số mảng trung gian, Map/Set, I/O và đầu ra bắt buộc.
5. **Đặt tên cho mục đích:** `isRelevantEnrollment` và `summarizeRevenue` thường quan trọng hơn việc đổi cú pháp.
6. **Chọn phương án hẹp:** một lượt duyệt, `some`, `find`, `Map`, `Set`, generator hoặc batch query khi thật sự phù hợp.
7. **Giữ ranh giới side effect:** đừng đồng thời biến xử lý tuần tự thành `Promise.all` hoặc làm mất giao dịch.
8. **Khóa hành vi:** test ca biên, dữ liệu trùng, thứ tự, input rỗng, mutation và lỗi.
9. **Đo trên workload đại diện:** thời gian, heap/GC và tác động tới API; không so microbenchmark đơn lẻ rồi kết luận.
10. **Ghi kết quả và giới hạn:** phương án nào được giữ, vì sao, đã kiểm trên tập dữ liệu nào, rủi ro còn chưa xác minh.

### Mẫu ghi chú pull request

```text
Vấn đề quan sát:
  filter -> map -> reduce tạo mảng trung gian cho dữ liệu lớn.

Hợp đồng:
  Chỉ CONFIRMED + không phải test enrollment.
  Giữ thứ tự ID và giữ bản ghi trùng theo input.
  Không mutation hoặc I/O trong phép tổng hợp.

Kích thước/đo lường:
  [n, tỷ lệ k/n, tần suất gọi, môi trường, profiling]

Phương án cũ:
  [lượt duyệt, allocations chính, độ phức tạp]

Phương án mới:
  [one pass / Map / Set / lazy / streaming / giữ nguyên]

Test:
  [empty, wrong course, status, duplicate, order, safe integer]

Đánh đổi:
  [khả năng đọc, heap, GC, ranh giới output, dữ liệu nguồn]

Kết luận:
  [lợi ích đo được, giới hạn và điều chưa biết]
```

## 21. Bài tập thực hành: báo cáo hoạt động học viên

Một job tạo danh sách học viên cần nhắc hoàn thành bài học. Dữ liệu minh họa:

```ts
type LearningActivity = Readonly<{
  learnerId: string;
  courseId: string;
  completed: boolean;
  isArchived: boolean;
  minutesSpent: number;
}>;

function buildReminderReport(
  activities: readonly LearningActivity[],
  courseId: string
) {
  const active = activities.filter(
    item => item.courseId === courseId && !item.isArchived
  );
  const unfinished = active.filter(item => !item.completed);
  const minutes = unfinished.map(item => item.minutesSpent);
  const totalMinutes = minutes.reduce((sum, value) => sum + value, 0);
  const learnerIds = unfinished.map(item => item.learnerId);

  return { learnerIds, totalMinutes };
}
```

Hợp đồng giả định: **giữ mọi bản ghi hoạt động chưa hoàn thành**, kể cả khi `learnerId` trùng; danh sách theo thứ tự nguồn, tổng `minutesSpent` của đúng những bản ghi ấy; không sửa input. Không có gửi thông báo hoặc I/O trong hàm này.

### Yêu cầu

1. **Lập bản đồ allocation:** có bao nhiêu mảng trung gian được tạo? Mảng nào là output bắt buộc?
2. **Ước lượng độ phức tạp:** nếu `n` hoạt động, `a` còn active và `u` chưa hoàn thành, hãy nêu lượt duyệt và thời gian tiệm cận.
3. **Viết phiên bản một lượt duyệt** với `for...of`, chỉ giữ accumulator cần thiết.
4. **Bảo vệ thứ tự và số lượng:** nếu hai bản ghi cùng `learnerId`, phiên bản mới có được dùng `Set` không?
5. **Nêu điều kiện nên giữ pipeline:** ví dụ dữ liệu ít và từng bước rất rõ.
6. **Chọn benchmark:** bạn sẽ kiểm với `n` nhỏ/lớn và tỷ lệ `u/n` thấp/cao như thế nào?
7. **Thêm test:** rỗng, khác course, archived, completed, trùng ID, thời lượng bằng 0, input không bị mutate.
8. **Giải thích vì sao** nếu job gửi thông báo bằng `Promise.all` thì đây là vấn đề khác so với chỉ giảm số mảng.
9. **Nếu cần chỉ một cờ “có học viên chưa hoàn thành”**, bạn sẽ chọn `filter` hay `some`? Vì sao?
10. **Nếu `activities` đến từ DB hàng triệu dòng**, có nên gọi `findAll()` rồi `filter` ở memory không, hay cân nhắc truy vấn/streaming? Nêu các rủi ro về sort và consistency.

### Gợi ý đối chiếu

- `active`, `unfinished` và `minutes` là **ba mảng trung gian**; `learnerIds` là output. Tổng thời gian vẫn là **`O(n)`** theo lượt duyệt, nhưng có thể có nhiều allocation theo số bản ghi qua từng bước.
- Với hợp đồng đã cho, một vòng có thể kiểm `courseId`, `isArchived` và `completed`, sau đó cộng `minutesSpent` và `push(learnerId)`. Không cần lưu các mảng tạm.
- Không dùng `Set` để loại người học trùng nếu output bắt buộc giữ **mọi bản ghi**.
- `some` phù hợp hơn nếu chỉ cần một boolean và có thể dừng sớm; `filter` tạo mảng tất cả phần tử thỏa điều kiện.
- Khi dùng DB hoặc stream, cần xác định **thứ tự ổn định**, snapshot/transaction, batch size, giới hạn bộ nhớ, xử lý lỗi và khả năng đóng cursor.
- Nếu `minutesSpent` không phải số nguyên hợp lệ hoặc vượt miền tổng, cần xác thực hợp đồng. Đó là vấn đề dữ liệu riêng, không nên âm thầm thay logic khi chỉ refactoring traversal.
- Không khẳng định one pass “tăng tốc X%” khi chưa benchmark đúng dữ liệu và runtime.

## 22. Ghi nhớ

**Chi phí cấp phát và cách duyệt dữ liệu là hai mặt của một quyết định thiết kế.** Một pipeline `filter/map/reduce` có thể dễ đọc và đúng; một vòng `for...of` có thể bớt mảng trung gian; `Map` hoặc `Set` có thể giảm số phép tìm kiếm; generator và streaming có thể giảm việc giữ dữ liệu đầu vào trong bộ nhớ. Mỗi lựa chọn mang **đánh đổi riêng về readability, bộ nhớ, CPU, I/O và ngữ nghĩa**.

Trước khi đổi một vòng lặp, hãy trả lời:

1. **Có dữ liệu trung gian nào thật sự không cần tạo không?**
2. **Có đang quét lại dữ liệu hoặc gọi I/O theo từng phần tử không?**
3. **Cách duyệt mới có giữ thứ tự, phần tử trùng, mutation, lỗi, side effect và khả năng dừng sớm không?**
4. **Có test và phép đo đại diện để chứng minh thay đổi là hữu ích không?**

**Một vòng lặp tốt không phải vòng có ít dòng nhất hoặc ít allocation nhất trong mọi hoàn cảnh.** Đó là vòng lặp **diễn đạt mục đích rõ ràng, giữ đúng hợp đồng và dùng tài nguyên tương xứng với nhu cầu thực tế**.
