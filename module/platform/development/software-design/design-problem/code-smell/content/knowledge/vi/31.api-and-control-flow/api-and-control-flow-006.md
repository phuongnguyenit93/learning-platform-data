# Nhận diện hàm trả nhiều loại kết quả khó phân biệt bằng hợp đồng

## Mục tiêu bài học

Một hàm có thể trả về nhiều loại giá trị: object khi thành công, null khi không có dữ liệu, false khi bị từ chối, một chuỗi mã khi có lỗi, hoặc ném exception trong một số nhánh. Cách làm này đôi khi có vẻ tiện vì caller chỉ cần gọi một hàm. Nhưng nếu mỗi loại kết quả không có ý nghĩa rõ ràng, người dùng API phải đoán dữ liệu đang biểu thị điều gì và viết nhiều nhánh điều khiển để suy luận trạng thái.

Ví dụ, một hàm tìm ghi danh có thể trả về:

```ts
Enrollment | null | false | "NOT_FOUND" | "DENIED"
```

Chỉ nhìn chữ ký này, caller không biết khi nào nhận null, khi nào nhận false, hay chuỗi nào là kết quả hợp lệ. Nếu một thay đổi thêm trạng thái mới mà caller không xử lý, lỗi có thể chỉ xuất hiện ở một luồng hiếm.

Bài học **“Nhận diện hàm trả nhiều loại kết quả khó phân biệt bằng hợp đồng”** giúp bạn đọc và đánh giá hợp đồng trả về của API, nhận ra các giá trị sentinel hoặc kiểu union mơ hồ, rồi chọn cách thiết kế kết quả có thể phân biệt rõ bằng type và ngữ nghĩa. Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**: học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi refactor.

Sau bài học, bạn có thể:

- Nhận ra hàm có nhiều kiểu kết quả nhưng không mô tả rõ ý nghĩa từng nhánh.
- Phân biệt dữ liệu thành công, không tìm thấy, không đủ điều kiện, từ chối quyền và lỗi kỹ thuật.
- Đánh giá cách dùng null, undefined, false, chuỗi mã, mảng rỗng và exception trong hợp đồng API.
- Thiết kế discriminated union hoặc Result type có trạng thái rõ, giúp TypeScript và caller kiểm tra đầy đủ các nhánh.
- Quyết định khi nào nên trả kết quả nghiệp vụ và khi nào nên ném exception.
- Làm rõ hợp đồng HTTP, async, side effect, nullability, version và tương thích ngược.
- Refactor caller nhiều nhánh mà không che lỗi hoặc thay đổi hành vi sản phẩm ngoài ý muốn.
- Viết test cho từng outcome, kiểm tra exhaustive handling và theo dõi chỉ số lỗi/nhánh chưa được xử lý.

## 1. Hợp đồng trả về là lời hứa của hàm

Một hàm không chỉ hứa rằng nó trả về một kiểu dữ liệu. Nó còn hứa **ý nghĩa của từng kết quả**, điều kiện để nhận kết quả đó và cách caller được phép phản ứng.

Ví dụ:

```ts
function findEnrollment(id: string): Enrollment | null;
```

Hợp đồng có thể hiểu là:

- Trả về Enrollment nếu tìm thấy bản ghi phù hợp.
- Trả về null nếu không có bản ghi.
- Lỗi database hoặc lỗi hạ tầng được báo theo một cơ chế riêng.

Nhưng nếu implementation còn trả false khi người dùng không có quyền, chuỗi WAITING khi ghi danh chưa xác nhận, hoặc undefined khi database timeout, hợp đồng đã rộng hơn kiểu khai báo. Caller buộc phải biết những quy ước ẩn.

Một hợp đồng tốt cần trả lời:

1. **Thành công là gì?** Dữ liệu nào được trả về và có bảo đảm bất biến nào?
2. **Không có kết quả là gì?** Đây có phải trường hợp bình thường hay là lỗi?
3. **Từ chối là gì?** Do điều kiện nghiệp vụ, quyền truy cập hay dữ liệu không hợp lệ?
4. **Lỗi kỹ thuật là gì?** Timeout, kết nối, response sai schema hoặc lỗi lập trình được xử lý ra sao?
5. **Caller phải làm gì?** Có thể retry, hiển thị thông báo, yêu cầu đăng nhập hay dừng workflow?
6. **Các nhánh có phân biệt được không?** Type system và test có giúp phát hiện nhánh bị bỏ quên không?

Nếu những câu trả lời này không rõ, hàm có thể có một **hợp đồng kết quả mơ hồ**.

## 2. Nhiều kiểu trả về không tự động là code smell

Một hàm trả về union type có thể hoàn toàn hợp lý nếu các biến thể được đặt tên và có ngữ nghĩa rõ.

Ví dụ:

```ts
type ParseResult =
  | { ok: true; value: Config }
  | { ok: false; reason: "INVALID_JSON" | "MISSING_FIELD" };
```

Hai nhánh đều là kết quả được dự kiến của thao tác parse. Caller có thể phân biệt bằng field ok và reason.

Ngược lại:

```ts
function parseConfig(input: string): Config | null | false | string;
```

Caller không biết string là nội dung hợp lệ, thông báo lỗi hay mã trạng thái. Kiểu union có nhiều thành viên nhưng không cung cấp một hợp đồng rõ.

| Dạng trả về | Có thể rõ ràng khi | Dễ mơ hồ khi |
| --- | --- | --- |
| Object hoặc null | null chỉ có nghĩa không tìm thấy | null được dùng cho không có quyền, timeout và dữ liệu lỗi |
| Boolean | Hàm trả lời một câu hỏi yes/no cụ thể | false đại diện nhiều nguyên nhân khác nhau |
| Union có discriminator | Mỗi nhánh có tên và payload riêng | Caller phải đoán nhánh từ kiểu field hoặc giá trị đặc biệt |
| Result type | Thành công và lỗi dự kiến được phân biệt | Error chỉ là chuỗi tự do, không có mã ổn định |
| Exception | Lỗi bất thường hoặc không thể tiếp tục | Exception được dùng thay cho mọi kết quả nghiệp vụ bình thường |
| Mảng rỗng | Không có phần tử là kết quả hợp lệ | Mảng rỗng đồng thời có nghĩa chưa tải, lỗi hoặc không được phép |

**Đừng đánh giá chỉ bằng số lượng kiểu.** Hãy xem caller có thể hiểu và xử lý từng outcome theo một hợp đồng ổn định hay không.

## 3. Các giá trị sentinel thường gây nhầm lẫn

Sentinel là giá trị đặc biệt được dùng để biểu thị một trạng thái thay vì dữ liệu thông thường. Sentinel có thể hữu ích, nhưng dễ tạo hợp đồng ngầm.

### 3.1. null và undefined

- null thường được dùng để biểu thị không có giá trị theo một hợp đồng rõ.
- undefined có thể biểu thị field chưa được gán, không được cung cấp hoặc kết quả không tồn tại.
- Dùng cả hai cho cùng một nghĩa khiến caller phải kiểm tra hai nhánh.
- Nếu một nhánh trả null và nhánh khác trả undefined tùy nguồn dữ liệu, caller có thể vô tình bỏ qua trường hợp.

Ví dụ:

```ts
function findById(id: string): Enrollment | null | undefined {
  if (id.length === 0) {
    return undefined;
  }

  const item = cache.get(id);
  return item ?? null;
}
```

Ở đây undefined có nghĩa input rỗng, còn null có nghĩa cache không tìm thấy. Hai trạng thái có ý nghĩa khác nhau nhưng chữ ký không cho biết vì sao chúng khác nhau. Nếu input rỗng là invalid, nên biểu diễn như validation error hoặc một outcome có tên.

### 3.2. false và null

```ts
function getEnrollment(id: string): Enrollment | null | false;
```

Nếu null nghĩa không tồn tại, false nghĩa không đủ quyền, caller vẫn phải biết sự khác nhau. Nhưng kiểu trả về không giải thích vì sao false xuất hiện và có thể dễ bị nhầm với một giá trị boolean hợp lệ khác.

### 3.3. Chuỗi rỗng và chuỗi mã

```ts
function loadDisplayName(id: string): string;
```

Nếu hàm trả chuỗi rỗng khi không tìm thấy, chuỗi ACCESS_DENIED khi không có quyền và tên hiển thị khi thành công, caller phải so sánh nội dung chuỗi để suy ra trạng thái. Một tên người dùng thật cũng có thể trùng với một mã đặc biệt nếu quy ước không được kiểm soát.

### 3.4. Mảng rỗng

Mảng rỗng thường là kết quả hợp lệ của truy vấn danh sách không có phần tử. Không nên tự động dùng nó để biểu thị:

- Chưa tải dữ liệu.
- Không đủ quyền.
- Lỗi nguồn dữ liệu.
- Bộ lọc không hợp lệ.
- Dịch vụ đang offline.

Nếu các trạng thái này quan trọng với caller, cần một contract riêng.

### 3.5. Số đặc biệt

Các giá trị như -1, 0 hoặc NaN đôi khi được dùng làm sentinel. Nhưng chúng có thể là dữ liệu hợp lệ trong một miền khác, hoặc gây lỗi khi caller quên kiểm tra. Hãy dùng kiểu kết quả có trạng thái thay vì dựa vào một con số ma thuật.

## 4. Ví dụ xuyên suốt: tìm ghi danh của học viên

Giả sử một use case cho phép học viên tra cứu ghi danh theo ID trong tenant hiện tại. Các outcome nghiệp vụ:

- Tìm thấy ghi danh thuộc tenant và người học hiện tại.
- Không tìm thấy ghi danh.
- Có bản ghi nhưng không thuộc phạm vi người học được phép xem.
- Bản ghi tồn tại nhưng chưa đủ điều kiện để tiếp tục một thao tác.
- Nguồn dữ liệu không khả dụng hoặc trả dữ liệu sai.

Các outcome này không đồng nghĩa:

| Outcome | Ý nghĩa | Hành động caller có thể chọn |
| --- | --- | --- |
| Found | Có dữ liệu hợp lệ | Hiển thị hoặc tiếp tục use case |
| Not found | Không có bản ghi trong phạm vi truy vấn | Hiển thị thông báo không tìm thấy |
| Forbidden | Không được phép truy cập | Từ chối hoặc yêu cầu quyền phù hợp |
| Ineligible | Bản ghi tồn tại nhưng chưa đủ điều kiện | Giải thích điều kiện nghiệp vụ |
| Technical failure | Không thể xác định kết quả do lỗi nguồn | Retry có kiểm soát hoặc báo lỗi hệ thống |

Trong các ví dụ tiếp theo, Enrollment, EnrollmentStatus, EnrollmentLookup và ViewModel là các kiểu domain/application đã được định nghĩa ở tầng tương ứng. Các dependency như database và currentLearnerId là placeholder để tập trung vào hợp đồng trả về; implementation persistence và xác thực không nằm trong phạm vi đoạn mã minh họa.

Ví dụ ban đầu có thể được viết như sau:

```ts
function findEnrollment(id: string): Enrollment | null | false | string {
  const row = database.find(id);

  if (!row) {
    return null;
  }

  if (row.learnerId !== currentLearnerId()) {
    return false;
  }

  if (row.status !== "CONFIRMED") {
    return "NOT_ELIGIBLE";
  }

  return row;
}
```

Caller phải biết:

- null nghĩa không tìm thấy.
- false nghĩa không có quyền.
- NOT_ELIGIBLE nghĩa chưa đủ điều kiện.
- Enrollment nghĩa thành công.

Nếu database.find ném lỗi, còn có một nhánh exception không thể hiện trong kiểu trả về. Hợp đồng thực tế vì thế không được mô tả đầy đủ.

**Vấn đề không nằm ở việc có nhiều outcome. Vấn đề là outcome không có tên và không được mô hình hóa rõ.**

## 5. Thiết kế discriminated union cho outcome nghiệp vụ

Một cách rõ hơn là tạo một union có field discriminator:

```ts
type EnrollmentLookupResult =
  | {
      kind: "FOUND";
      enrollment: Enrollment;
    }
  | {
      kind: "NOT_FOUND";
    }
  | {
      kind: "FORBIDDEN";
    }
  | {
      kind: "NOT_ELIGIBLE";
      currentStatus: EnrollmentStatus;
    };
```

Hàm có thể trả:

```ts
function findEnrollment(
  query: EnrollmentLookup
): Promise<EnrollmentLookupResult>;
```

Ý nghĩa từng nhánh được thể hiện ngay trong type:

- FOUND mang dữ liệu enrollment.
- NOT_FOUND không mang dữ liệu bản ghi.
- FORBIDDEN biểu thị caller không được truy cập.
- NOT_ELIGIBLE mang trạng thái hiện tại để caller giải thích điều kiện.

Lỗi kỹ thuật có thể được biểu diễn bằng exception theo chính sách của ứng dụng, hoặc được đưa vào union nếu caller cần xử lý như một outcome dự kiến. Điều quan trọng là **chọn một cách nhất quán và ghi rõ contract**.

### Vì sao discriminator có ích?

- Caller không cần đoán kiểu bằng typeof hoặc so sánh chuỗi.
- Mỗi outcome có tên ổn định.
- TypeScript có thể thu hẹp kiểu sau khi kiểm tra kind.
- Khi thêm outcome mới, exhaustive check có thể phát hiện caller chưa xử lý.
- Test có thể xác nhận từng nhánh một cách rõ ràng.

## 6. Viết caller theo từng nhánh rõ ràng

```ts
async function showEnrollment(
  query: EnrollmentLookup
): Promise<ViewModel> {
  const result = await findEnrollment(query);

  switch (result.kind) {
    case "FOUND":
      return {
        state: "ready",
        title: result.enrollment.courseTitle
      };

    case "NOT_FOUND":
      return { state: "empty" };

    case "FORBIDDEN":
      return { state: "access-denied" };

    case "NOT_ELIGIBLE":
      return {
        state: "blocked",
        status: result.currentStatus
      };
  }
}
```

Mỗi nhánh phản ánh một trạng thái có nghĩa. Không cần kiểm tra xem kết quả có phải string, boolean hay object.

Để kiểm tra exhaustive handling, có thể dùng hàm nhận giá trị never:

```ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_RESULT_VARIANT");
}

function toViewModel(result: EnrollmentLookupResult): ViewModel {
  switch (result.kind) {
    case "FOUND":
      return { state: "ready", title: result.enrollment.courseTitle };
    case "NOT_FOUND":
      return { state: "empty" };
    case "FORBIDDEN":
      return { state: "access-denied" };
    case "NOT_ELIGIBLE":
      return { state: "blocked", status: result.currentStatus };
    default:
      return assertNever(result);
  }
}
```

Nếu thêm nhánh mới mà quên cập nhật switch, TypeScript có thể báo lỗi tại exhaustive check. Điều này hữu ích khi compiler được cấu hình nghiêm và type không bị ép thành any.

**Lưu ý:** exhaustive check ở compile-time không thay thế validation dữ liệu runtime. JSON từ API hoặc message broker vẫn cần được parse/validate.

## 7. Khi nào dùng Result type?

Nếu hàm có nhiều lỗi dự kiến mà caller cần xử lý, có thể dùng một Result type tổng quát:

```ts
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };
```

Ví dụ:

```ts
type EnrollmentError =
  | { code: "NOT_FOUND" }
  | { code: "FORBIDDEN" }
  | { code: "NOT_ELIGIBLE"; status: EnrollmentStatus };

type FindEnrollmentResult = Result<Enrollment, EnrollmentError>;
```

Cách dùng:

```ts
const result = await reader.findById(query);

if (result.ok) {
  return renderEnrollment(result.value);
}

switch (result.error.code) {
  case "NOT_FOUND":
    return showNotFound();

  case "FORBIDDEN":
    return showAccessDenied();

  case "NOT_ELIGIBLE":
    return showIneligible(result.error.status);
}
```

Result type phù hợp khi lỗi là một phần của hợp đồng và caller có thể xử lý theo từng mã. Nhưng đừng biến mọi lỗi runtime thành một enum khổng lồ. Lỗi lập trình, lỗi invariant hoặc lỗi hạ tầng không thể phục hồi có thể cần exception và logging phù hợp.

### Discriminated union và Result khác nhau thế nào?

- Discriminated union có thể mô hình hóa cả success và các trạng thái nghiệp vụ như những biến thể cùng cấp.
- Result thường tách success value khỏi error value.
- Nếu "không tìm thấy" là kết quả bình thường của một query, có thể dùng union gồm FOUND/NOT_FOUND.
- Nếu mọi outcome không thành công đều được caller xử lý như lỗi của thao tác, Result có thể rõ hơn.
- Không có quy tắc bắt buộc; chọn theo ngữ nghĩa của use case và cách caller xử lý.

## 8. Phân biệt outcome nghiệp vụ với lỗi kỹ thuật

Không nên gộp các tình huống khác bản chất vào một nhánh ERROR chung.

| Tình huống | Phân loại thường gặp | Vì sao |
| --- | --- | --- |
| Không tìm thấy bản ghi | Outcome nghiệp vụ | Có thể là kết quả bình thường của truy vấn |
| Chưa đủ điều kiện | Outcome nghiệp vụ | Caller có thể giải thích và hướng dẫn bước tiếp |
| Không có quyền | Security/authorization outcome | Cần tránh tiết lộ dữ liệu và áp dụng policy |
| Database timeout | Lỗi kỹ thuật | Không thể kết luận bản ghi không tồn tại |
| JSON sai schema | Lỗi dữ liệu/contract | Nguồn trả về không đáp ứng lời hứa |
| Bug null dereference | Lỗi lập trình | Không nên biến thành một kết quả nghiệp vụ bình thường |
| Hủy request | Control outcome | Caller có thể không cần hiển thị lỗi thông thường |

Ví dụ nguy hiểm:

```ts
async function findEnrollment(id: string): Promise<Enrollment | null> {
  try {
    return await repository.findById(id);
  } catch {
    return null;
  }
}
```

Nếu repository timeout, hàm trả null và caller hiển thị "Không tìm thấy". Người dùng có thể thử tạo lại ghi danh hoặc support điều tra sai hướng.

Nếu contract quy định null chỉ có nghĩa không tìm thấy, **đừng dùng null để che lỗi kỹ thuật**.

## 9. Khi nào nên ném exception?

Exception thường phù hợp với lỗi khiến thao tác không thể tiếp tục theo contract, hoặc tình huống caller không thể xử lý như một kết quả bình thường tại điểm gọi.

Có thể cân nhắc exception khi:

- Database không khả dụng và use case không thể hoàn thành.
- Dữ liệu từ nguồn vi phạm invariant quan trọng.
- Một lỗi lập trình khiến trạng thái không hợp lệ.
- Một dependency hạ tầng ném lỗi mà application boundary cần phân loại/log.

Có thể cân nhắc Result hoặc union khi:

- Không tìm thấy là một kết quả bình thường.
- Một điều kiện nghiệp vụ có thể không đạt và UI cần phản hồi riêng.
- Caller cần phân biệt các mã từ chối để chọn hành động.
- API được thiết kế để không dùng exception cho flow điều khiển thông thường.

Không nên dùng exception làm một nhánh thay thế cho mọi điều kiện nghiệp vụ, nhưng cũng không nên bắt mọi exception rồi biến thành Result chung chung.

### Một quy tắc thực dụng

**Outcome được dự kiến và caller có thể xử lý** thường nên được mô hình hóa trong contract. **Lỗi bất thường hoặc không thể phục hồi tại tầng hiện tại** có thể được ném và xử lý ở boundary thích hợp.

Quy tắc này cần điều chỉnh theo ngôn ngữ, framework và convention của hệ thống.

## 10. Không làm mất ngữ nghĩa khi chuẩn hóa kiểu trả về

Giả sử API cũ trả:

```ts
Enrollment | null | false | "NOT_ELIGIBLE"
```

Khi refactor, không nên chuyển tất cả nhánh không thành công thành:

```ts
{ ok: false }
```

Caller sẽ mất khả năng phân biệt:

- Không tìm thấy.
- Không có quyền.
- Không đủ điều kiện.
- Lỗi kỹ thuật.

Nếu UI trước đây hiển thị các thông báo khác nhau, việc gộp outcome có thể là thay đổi hành vi sản phẩm. Hãy lập bảng mapping trước:

| Kết quả cũ | Ý nghĩa đã xác minh | Kết quả mới |
| --- | --- | --- |
| Enrollment object | Tìm thấy và được phép xem | FOUND |
| null | Không có bản ghi | NOT_FOUND |
| false | Không được phép xem | FORBIDDEN |
| NOT_ELIGIBLE | Trạng thái chưa đủ điều kiện | NOT_ELIGIBLE + status |
| Repository exception | Lỗi nguồn dữ liệu | Exception/read error |

Nếu chưa biết false đang được dùng cho trường hợp nào, đừng tự gán nghĩa. Tìm caller, test, log và lịch sử thay đổi để xác minh.

## 11. Không phải query nào cũng cần union nhiều nhánh

Một hàm đơn giản:

```ts
function findById(id: EnrollmentId): Promise<Enrollment | null>;
```

có thể là hợp đồng tốt nếu:

- Không tìm thấy là outcome duy nhất ngoài thành công.
- Authorization được xử lý ở boundary khác và không bị che.
- Lỗi hạ tầng được giữ riêng.
- Caller không cần phân biệt thêm các trạng thái.
- Nullability được kiểm tra ở mọi call site.

Không thêm Result wrapper chỉ để làm API trông "enterprise". Abstraction mới có chi phí: thêm type, mapping, nhánh và test. Chỉ mở rộng contract khi có outcome thật sự khác và caller cần biết.

| Nhu cầu | Hợp đồng có thể phù hợp |
| --- | --- |
| Tìm hoặc không tìm | T hoặc null |
| Kiểm tra một điều kiện yes/no duy nhất | Boolean |
| Thành công hoặc một số lỗi dự kiến | Result<T, E> |
| Nhiều outcome nghiệp vụ khác nhau | Discriminated union |
| Nhiều kết quả theo thứ tự | Promise<readonly T[]> |
| Streaming | AsyncIterable<T> |
| Lỗi bất thường | Exception theo boundary |

Đây là gợi ý, không phải luật cứng. Hợp đồng phải khớp semantics của thao tác.

## 12. Boolean trả về có đủ thông tin không?

Một hàm tên canEnroll có thể trả boolean hợp lý nếu caller chỉ cần biết có thể tiếp tục hay không.

Nhưng nếu UI cần giải thích vì sao không thể ghi danh, boolean có thể quá nghèo thông tin.

```ts
function canEnroll(course: Course, learner: Learner): boolean;
```

Caller chỉ biết true/false. Nếu false có thể do khóa đã đầy, học viên chưa hoàn thành prerequisite, khóa đã đóng hoặc tenant không cho phép, caller phải gọi thêm nhiều API để đoán.

Một kết quả giàu nghĩa hơn:

```ts
type EnrollmentEligibility =
  | { eligible: true }
  | { eligible: false; reason: "COURSE_FULL" }
  | { eligible: false; reason: "PREREQUISITE_MISSING" }
  | { eligible: false; reason: "REGISTRATION_CLOSED" };
```

Có thể mở rộng payload nếu caller cần dữ liệu giải thích. Không nên trả quá nhiều dữ liệu nhạy cảm; reason code công khai cần được thiết kế theo security contract.

### Boolean vẫn đúng khi câu hỏi chỉ có hai trạng thái

Ví dụ isExpired có thể trả boolean nếu không cần phân biệt nhiều lý do. Nếu caller cần biết hết hạn do policy nào, hoặc trạng thái chưa được xác định vì lỗi nguồn, boolean không còn đủ.

## 13. Giá trị rỗng và collection contract

Với API danh sách:

```ts
function listEnrollments(filter: Filter): Promise<Enrollment[]>;
```

Một mảng rỗng thường biểu thị truy vấn thành công nhưng không có phần tử phù hợp. Không nên trả null cho cùng tình huống ở một implementation khác nếu contract đã chọn mảng.

Cần ghi rõ:

- Danh sách rỗng có phải là kết quả hợp lệ không?
- API có phân biệt chưa tải và đã tải không?
- Kết quả có phân trang không?
- Thứ tự có được bảo đảm không?
- Có thể trả một phần kết quả khi nguồn lỗi không?
- Dữ liệu có snapshot tại một thời điểm không?

Nếu cần trạng thái loading, đó thường là trạng thái của UI/application workflow chứ không nên lén gắn vào kiểu trả về của repository.

## 14. Kết quả async và cancellation

Một hàm async có thể trả:

```ts
Promise<Enrollment | null>
```

Hợp đồng còn cần nói rõ:

- Promise reject trong trường hợp nào?
- Request bị hủy có reject, resolve một outcome riêng hay trả null?
- Timeout có được phân biệt với cancellation không?
- Caller có thể retry không?
- Retry có an toàn khi thao tác có side effect không?
- Kết quả có thể stale do cache không?

Cancellation không giống not found. Nếu request bị hủy mà hàm trả null, caller có thể hiểu nhầm là dữ liệu không tồn tại.

Một kiểu outcome có thể là:

```ts
type LoadResult<T> =
  | { kind: "LOADED"; value: T }
  | { kind: "NOT_FOUND" }
  | { kind: "CANCELLED" };
```

Lỗi hạ tầng vẫn có thể reject theo contract. Chỉ đưa CANCELLED vào union nếu caller cần xử lý cancellation như một kết quả có thể quan sát tại tầng này.

## 15. Hợp đồng HTTP: status code và response body

Một API HTTP có nhiều status code là điều bình thường, nhưng các code phải có nghĩa ổn định.

Ví dụ một endpoint tra cứu ghi danh có thể dùng:

| HTTP status | Ý nghĩa có thể chọn | Lưu ý |
| --- | --- | --- |
| 200 | Tìm thấy và trả dữ liệu | Body theo schema công bố |
| 404 | Không tìm thấy trong phạm vi được phép | Có thể dùng để tránh tiết lộ tài nguyên |
| 403 | Đã xác định caller nhưng không đủ quyền | Policy có thể chọn 404 thay vì 403 |
| 400 | Request không hợp lệ | Không dùng cho lỗi hạ tầng |
| 401 | Chưa xác thực | Khác với không có quyền trên tài nguyên |
| 409 | Xung đột trạng thái nghiệp vụ | Body cần mã lỗi rõ |
| 429 | Giới hạn tốc độ | Có thể có Retry-After |
| 5xx | Lỗi server/dependency | Không biến thành 404 |

Bảng này là một lựa chọn minh họa; API thật phải tuân theo contract và chính sách bảo mật của sản phẩm. Đặc biệt, việc trả 403 hay 404 có thể là quyết định có chủ đích để tránh tiết lộ tài nguyên tồn tại.

### Body cũng cần discriminator hoặc error code

```json
{
  "error": {
    "code": "ENROLLMENT_NOT_ELIGIBLE",
    "message": "Enrollment cannot be confirmed in its current state"
  }
}
```

Caller nên dựa vào code ổn định, không parse câu message để quyết định flow. Message có thể được dịch hoặc thay đổi; code thuộc contract versioned.

## 16. Đừng dùng exception message làm discriminator

Ví dụ mong manh:

```ts
try {
  await confirmEnrollment(id);
} catch (error) {
  if (error instanceof Error && error.message.includes("not found")) {
    return showNotFound();
  }
}
```

Message dành cho người đọc log hoặc chẩn đoán, không nên là protocol. Nó có thể thay đổi ngôn ngữ, wording hoặc thêm ngữ cảnh mà không chủ ý phá caller.

Dùng error class hoặc error code:

```ts
class EnrollmentNotFoundError extends Error {
  readonly code = "ENROLLMENT_NOT_FOUND";
}

class EnrollmentConflictError extends Error {
  readonly code = "ENROLLMENT_CONFLICT";
}
```

Hoặc dùng Result type nếu các lỗi đó là outcome dự kiến. Điều quan trọng là **một discriminator ổn định và có type**, không phải kỹ thuật cụ thể.

## 17. Tránh kiểu union quá rộng và không thể kiểm soát

Một hợp đồng như:

```ts
type ApiResult =
  | Enrollment
  | Course
  | Payment
  | string
  | number
  | boolean
  | null
  | undefined;
```

không cho caller biết operation đang trả dữ liệu gì. Có thể nó là dấu hiệu của một hàm đa trách nhiệm, một API generic thiếu ràng buộc hoặc một abstraction đã gom nhiều use case khác nhau.

Hãy xem:

- Có nên tách method theo trách nhiệm?
- Các kết quả có cùng một khái niệm domain không?
- Caller có phải dùng typeof, in, instanceof và so sánh sentinel liên tục không?
- Có thể tạo object result có discriminator không?
- Có đang dùng unknown/any để né contract không?
- Có thể giữ generic type mà vẫn ràng buộc error/result shape không?

Đừng ép tất cả operation thành một execute trả unknown chỉ để có một interface duy nhất.

## 18. Long Method và nhiều nhánh xử lý kết quả

Một hàm trả về mơ hồ thường khiến caller có nhiều nhánh:

```ts
const result = await findEnrollment(id);

if (result === null) {
  // ...
} else if (result === false) {
  // ...
} else if (result === "NOT_ELIGIBLE") {
  // ...
} else if (typeof result === "string") {
  // ...
} else {
  // ...
}
```

Khi thêm outcome mới, nhiều caller phải được cập nhật. Nhánh lồng nhau có thể làm method dài, khó đọc và dễ bỏ sót.

Đây có thể dẫn đến **Long Method** hoặc **Repeated Conditionals**. Nhưng không nên chỉ Extract Method để che sự mơ hồ. Trước tiên hãy làm rõ contract, sau đó tách phần xử lý theo outcome nếu mỗi nhánh có trách nhiệm riêng.

Một switch theo discriminator thường dễ review hơn chuỗi kiểm tra kiểu và giá trị đặc biệt.

## 19. Duplicate Code và cách xử lý outcome không thống nhất

Nếu nhiều controller tự diễn giải null, false, chuỗi mã và exception, chúng có thể lặp cùng một logic mapping.

Ví dụ:

- Controller A xem false là forbidden.
- Controller B xem false là not found.
- Controller C xem chuỗi bất kỳ là thông báo.
- Job nền bỏ qua null nhưng retry exception.

Đây là rủi ro Duplicate Code và **không nhất quán hành vi**. Khi chuẩn hóa, hãy đặt mapping ở đúng application/API boundary. Không nhất thiết tạo một utility toàn cục biết mọi màn hình; mỗi use case có thể có cách trình bày riêng nhưng phải dùng cùng semantics đầu vào.

## 20. Quyền sở hữu của kết quả và dữ liệu nhạy cảm

Một outcome có thể mang dữ liệu nội bộ mà caller không được phép thấy. Ví dụ:

```ts
type LookupResult =
  | { kind: "FOUND"; enrollment: Enrollment }
  | { kind: "FORBIDDEN"; actualOwnerId: string };
```

Trả actualOwnerId trong nhánh FORBIDDEN có thể vô tình tiết lộ thông tin. Result type rõ ràng không tự động an toàn.

Kiểm tra:

- Caller có được biết bản ghi tồn tại không?
- Error code có tiết lộ tenant hoặc user ID không?
- Log có ghi payload nhạy cảm không?
- Có phân biệt authorization failure với not found theo policy không?
- DTO có chứa field nội bộ không cần cho caller?
- Adapter có đang trả domain entity đầy đủ qua API công khai không?

Hợp đồng cần vừa rõ vừa tuân thủ boundary bảo mật.

## 21. Refactor từ sentinel sang Result từng bước

Một lộ trình an toàn:

1. **Tìm tất cả caller** của hàm và ghi lại cách họ diễn giải từng giá trị.
2. **Đọc implementation và test** để xác định nghĩa thực tế của null, false, string, exception và các giá trị đặc biệt.
3. **Lập outcome matrix** gồm success, not found, forbidden, ineligible, cancellation và technical failure nếu có.
4. **Xác nhận semantics với domain/API owner**; không suy đoán ý nghĩa từ tên chuỗi.
5. **Thiết kế type mới** có discriminator và payload tối thiểu cần thiết.
6. **Viết contract test** cho từng outcome và các lỗi hạ tầng.
7. **Thêm adapter hoặc method mới** nếu API cũ đang được dùng công khai.
8. **Chuyển caller theo nhóm**, kiểm tra hành vi hiển thị và retry.
9. **Theo dõi nhánh cũ còn được dùng** trước khi deprecate hoặc xóa.
10. **Gỡ sentinel cũ** khi đã xác nhận consumer và version tương thích.

Không thay đổi kiểu trả về công khai mà không kiểm tra SDK, plugin, serialization và caller ngoài repository.

### Adapter tương thích

Nếu cần giữ API cũ trong thời gian chuyển đổi, có thể tạo adapter chuyển Result mới sang contract cũ:

```ts
async function findEnrollmentLegacy(
  query: EnrollmentLookup
): Promise<Enrollment | null | false> {
  const result = await findEnrollmentResult(query);

  switch (result.kind) {
    case "FOUND":
      return result.enrollment;
    case "NOT_FOUND":
      return null;
    case "FORBIDDEN":
      return false;
  }
}
```

Đây chỉ là ví dụ khi contract cũ thực sự quy định null và false theo hai nghĩa đó. Adapter nên có owner, test và thời hạn tương thích; nếu giữ mãi, nó có thể trở thành Middle Man và duy trì hai hợp đồng song song.

## 22. Kiểm thử từng outcome

Một bộ test nên bao phủ mỗi biến thể được công bố.

| Trường hợp | Kết quả mong muốn | Caller phải chứng minh |
| --- | --- | --- |
| Tìm thấy bản ghi | FOUND | Dùng đúng dữ liệu |
| Không có bản ghi | NOT_FOUND | Hiển thị trạng thái rỗng/không tìm thấy |
| Không có quyền | FORBIDDEN hoặc policy tương đương | Không lộ dữ liệu |
| Chưa đủ điều kiện | NOT_ELIGIBLE | Hiển thị lý do phù hợp |
| Timeout | Technical failure | Không hiển thị nhầm not found |
| Response sai schema | Invalid data error | Không tạo object giả |
| Request bị hủy | CANCELLED nếu contract có nhánh này | Không hiển thị lỗi nghiệp vụ giả |

Ví dụ:

```ts
test("not found is distinct from a source failure", async () => {
  const missing = await findEnrollmentResult({
    enrollmentId: "E-MISSING",
    tenantId: "T-1"
  });

  expect(missing).toEqual({ kind: "NOT_FOUND" });

  repository.findById = async () => {
    throw new Error("database unavailable");
  };

  await expect(
    findEnrollmentResult({
      enrollmentId: "E-1",
      tenantId: "T-1"
    })
  ).rejects.toThrow();
});
```

Đây là pseudocode; test thực nên dùng dependency injection hoặc fake riêng thay vì gán trực tiếp method trên singleton. Ý chính là không để technical failure bị chuyển thành outcome NOT_FOUND.

## 23. Test exhaustive handling và contract evolution

Khi thêm outcome mới, mọi caller quan trọng cần được đánh giá. TypeScript có thể giúp bằng never:

```ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_VARIANT");
}
```

Nếu type union được mở rộng, switch có exhaustive check sẽ không còn compile cho đến khi xử lý nhánh mới.

Nhưng với API versioned hoặc JSON runtime, consumer có thể dùng phiên bản cũ và nhận code mới. Cần xác định:

- Unknown outcome được xử lý như thế nào?
- Có version trong response không?
- Có thể forward-compatible bằng nhánh UNKNOWN không?
- Có nên dùng error code ổn định và fallback an toàn?
- Unknown có được log/metric để theo dõi không?

**Exhaustive compile-time handling chỉ áp dụng trong phạm vi type mà compiler biết.** Nó không tự bảo vệ consumer chạy phiên bản khác.

## 24. Các dấu hiệu để đo hợp đồng kết quả mơ hồ

| Tín hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Số kiểu union không có discriminator | Caller phải suy luận bằng kiểu/giá trị | Union nhỏ vẫn có thể rõ theo ngữ cảnh |
| Số sentinel khác nhau | Có nhiều trạng thái ẩn | Một số sentinel có contract hợp lệ |
| Số caller kiểm tra null và false cùng lúc | Semantics có thể chồng lấn | Cần đọc implementation và caller |
| Số chuỗi magic được so sánh | Error/result code chưa chuẩn hóa | Chuỗi code ổn định có thể hợp lệ |
| Số exception bị catch rồi đổi thành null | Lỗi kỹ thuật có thể bị che | Cần xác minh exception cụ thể |
| Số nhánh caller lặp lại | Mapping outcome bị phân tán | Mỗi UI có thể trình bày khác nhau |
| Số outcome không có test | Contract chưa được bảo vệ | Test có thể nằm ở tầng tích hợp |
| Số lần thêm outcome làm sửa nhiều caller | API có thể gây Shotgun Surgery | Thay đổi contract công khai đôi khi cần cập nhật |
| Số lỗi runtime do nhánh không xử lý | Thiếu exhaustive handling | Cần trace và root cause |
| Tỷ lệ response UNKNOWN | Version mismatch hoặc client cũ | Không tự động là lỗi server |

Không có ngưỡng phổ quát kiểu “union trên ba kiểu là smell”. Hãy đo **mức độ caller phải đoán nghĩa và tác động khi contract thay đổi**.

## 25. Những sai lầm thường gặp

### 25.1. Đổi mọi thứ thành Result

Nếu hàm chỉ tìm một bản ghi và null là outcome duy nhất, thêm wrapper Result có thể chỉ làm code dài hơn. Dùng abstraction khi có nhu cầu phân biệt thật.

### 25.2. Dùng một mã ERROR chung

Một nhánh ERROR duy nhất có thể che khác biệt giữa not found, forbidden, validation và source unavailable. Caller không thể chọn hành động đúng.

### 25.3. Trả object rỗng khi không tìm thấy

Object giả có thể vượt qua kiểm tra null và làm caller xử lý như dữ liệu hợp lệ. Dùng outcome rõ.

### 25.4. Catch mọi exception rồi trả false

Điều này khiến timeout, bug và lỗi quyền bị gộp. Nó cũng có thể làm hệ thống fail-open hoặc fail-closed không đúng policy.

### 25.5. Dựa vào message để quyết định flow

Message không phải discriminator ổn định. Dùng error class/code hoặc Result type.

### 25.6. Dùng boolean khi caller cần lý do

Nếu caller phải gọi thêm nhiều API để suy ra vì sao false, hãy xem một eligibility result có reason code.

### 25.7. Tạo union chứa cả dữ liệu không liên quan

Union quá rộng có thể là dấu hiệu hàm đang làm nhiều trách nhiệm. Tách operation hoặc định nghĩa result theo từng use case.

### 25.8. Quên compatibility

Thay null thành exception hoặc đổi response body có thể phá consumer. Cần version/deprecation và test contract.

## 26. Quy trình chẩn đoán và lựa chọn

```mermaid
flowchart TD
    A["Hàm có nhiều kiểu hoặc sentinel"] --> B["Liệt kê outcome từ implementation và caller"]
    B --> C["Xác định nghĩa của từng outcome"]
    C --> D{"Outcome có phân biệt và được contract hóa?"}
    D -- "Có" --> E["Giữ kiểu hiện tại; bổ sung test nếu thiếu"]
    D -- "Không" --> F["Phân biệt business outcome và technical failure"]
    F --> G{"Caller cần xử lý từng outcome riêng?"}
    G -- "Không" --> H["Dùng kiểu tối thiểu đủ nghĩa"]
    G -- "Có" --> I["Thiết kế discriminated union hoặc Result"]
    I --> J["Viết exhaustive/contract tests"]
    H --> J
    J --> K["Chuyển caller và bảo vệ compatibility"]
```

Các bước review:

1. Liệt kê kiểu trả về tĩnh và mọi giá trị thực tế mà implementation có thể tạo.
2. Tìm caller, kể cả callback, job, API adapter và consumer ngoài module khi có.
3. Viết outcome matrix với ý nghĩa, điều kiện, dữ liệu và hành động caller.
4. Tách outcome nghiệp vụ khỏi lỗi kỹ thuật và cancellation.
5. Chọn hợp đồng tối thiểu có discriminator hoặc nullability rõ.
6. Kiểm tra caller có thể xử lý exhaustive không.
7. Viết test cho từng nhánh và lỗi kỹ thuật.
8. Đánh giá side effect, quyền, retry, version và tương thích.
9. Chuyển caller theo từng bước và theo dõi nhánh cũ.
10. Xem lại Long Method, Duplicate Code và Shotgun Surgery sau khi contract rõ.

### Mẫu ghi chú review

```text
Hàm/API:
  [...]

Kiểu trả về hiện tại:
  [...]

Các outcome thực tế:
  - Giá trị:
    Ý nghĩa:
    Điều kiện:
    Caller:
  - Giá trị:
    Ý nghĩa:
    Điều kiện:
    Caller:

Outcome nghiệp vụ:
  [...]

Lỗi kỹ thuật:
  [...]

Contract đề xuất:
  [...]

Tương thích:
  [caller, SDK, version, serialization]

Test:
  [mỗi outcome, technical failure, unknown variant]

Điều chưa xác minh:
  [...]
```

## 27. Bài tập thực hành: kiểm tra điều kiện ghi danh

Một hàm cũ được dùng trong controller và job nền:

```ts
type LegacyCheck =
  | Enrollment
  | null
  | false
  | "WAITING"
  | "CLOSED";

function checkEnrollment(
  enrollmentId: string
): Promise<LegacyCheck> {
  // Implementation được lược bớt.
  throw new Error("not implemented");
}
```

Thông tin từ tài liệu cũ (giả định của bài tập):

- Enrollment object: tìm thấy và đã được xác nhận.
- null: không tìm thấy.
- false: học viên hiện tại không có quyền xem.
- WAITING: ghi danh đang chờ thanh toán.
- CLOSED: đợt ghi danh đã đóng.
- Database timeout: Promise reject.
- Một số caller hiện chỉ kiểm tra điều kiện falsy và coi mọi trường hợp falsy là không tìm thấy.

### Câu hỏi

1. Liệt kê tất cả outcome nghiệp vụ và lỗi kỹ thuật.
2. Vì sao kiểm tra falsy làm mất khác biệt giữa null và false?
3. Nếu caller cần hiển thị WAITING và CLOSED khác nhau, boolean có đủ không?
4. Thiết kế discriminated union với FOUND, NOT_FOUND, FORBIDDEN, WAITING và CLOSED.
5. Nên biểu diễn database timeout bằng outcome hay exception trong contract này? Nêu lý do.
6. Viết switch exhaustive để chuyển result thành ViewModel.
7. Viết test cho mỗi outcome và một test chứng minh timeout không thành NOT_FOUND.
8. Nếu API công khai đang trả LegacyCheck, chuyển đổi theo version/deprecation ra sao?
9. Nếu job nền chỉ cần biết enrollment có thể tiếp tục hay không, có nên dùng cùng result đầy đủ hay một policy function riêng?
10. Nêu một trường hợp null là hợp đồng đủ rõ và không cần Result wrapper.

### Gợi ý đối chiếu

- Kiểm tra falsy gộp null và false, trong khi chúng có nghĩa khác nhau theo giả định bài tập.
- WAITING và CLOSED là outcome nghiệp vụ có reason khác nhau; caller có thể cần hành động khác nhau.
- Một union có discriminator giúp caller kiểm tra từng nhánh rõ ràng.
- Database timeout là lỗi kỹ thuật; không được đổi thành NOT_FOUND.
- Job nền có thể gọi một policy function trả eligibility nếu nó chỉ cần một quyết định, nhưng policy phải giữ được lý do nếu vận hành cần biết.
- API công khai cần compatibility adapter hoặc version mới; không đổi kiểu trả về âm thầm.
- T|null phù hợp nếu không tìm thấy là outcome duy nhất ngoài thành công và các lỗi khác được giữ riêng.

## 28. Ghi nhớ

Một hàm trả nhiều loại kết quả không tự động là code smell. Vấn đề xuất hiện khi **caller không thể phân biệt ý nghĩa từng kết quả theo một hợp đồng ổn định**, phải suy luận từ sentinel, chuỗi đặc biệt hoặc exception message, hoặc bỏ sót nhánh khi API phát triển.

Trước khi refactor, hãy hỏi:

1. **Mỗi giá trị trả về thực sự có nghĩa gì và điều kiện nào tạo ra nó?**
2. **Outcome nào là nghiệp vụ bình thường, outcome nào là lỗi kỹ thuật?**
3. **Caller có cần xử lý từng outcome khác nhau không?**
4. **Có thể dùng nullability rõ, boolean có nghĩa hẹp, Result type hay discriminated union không?**
5. **Type system và test có phát hiện nhánh mới chưa được xử lý không?**
6. **Việc đổi contract có giữ quyền, side effect, retry, version và compatibility không?**

Đích đến không phải làm mọi hàm trả một kiểu duy nhất. Đích đến là **mỗi kết quả có ý nghĩa rõ, caller biết cách phản ứng, lỗi kỹ thuật không bị che và thay đổi hợp đồng có thể được kiểm chứng bằng type, test và bằng chứng sử dụng**.
