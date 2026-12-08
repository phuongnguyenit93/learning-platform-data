# Đối chiếu tên gọi, tham số, kết quả và hợp đồng hành vi

## Mục tiêu bài học

Trong chương **Giao diện thiếu thống nhất (Inconsistent Interfaces)**, vấn đề không chỉ là hai method cùng làm một việc nhưng đặt tên khác nhau. Một lớp có thể trả `null` khi không tìm thấy bản ghi, lớp khác ném lỗi; một API nhận ID kèm tenant trong khi API khác chỉ nhận ID; một implementation đọc dữ liệu tại thời điểm hiện tại, implementation còn lại trả snapshot trong cache. Dù các chữ ký trông gần giống, **người gọi không thể thay thế chúng cho nhau mà không biết các ngoại lệ và quy tắc riêng**.

Bài học **“Đối chiếu tên gọi, tham số, kết quả và hợp đồng hành vi”** hướng dẫn cách kiểm tra sự nhất quán ở bốn tầng: **từ vựng**, **đầu vào**, **đầu ra** và **ngữ nghĩa thực thi**. Nội dung thuộc phạm vi học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery: ta cần chứng minh tác hại bằng ngữ cảnh, test, lịch sử thay đổi và chỉ số, rồi chọn refactoring phù hợp chứ không đổi tên hoặc ép mọi API vào cùng interface một cách máy móc.

Sau bài học, bạn có thể:

- Phát hiện API có vẻ cùng trách nhiệm nhưng **khác tên, thứ tự tham số, đơn vị, nullability hoặc kết quả lỗi**.
- Phân biệt **giao diện không nhất quán** với **những thao tác vốn có nghiệp vụ hoặc ranh giới khác nhau**.
- Lập **ma trận đối chiếu** về tên gọi, tham số, kết quả và hợp đồng hành vi.
- Xây dựng hợp đồng thống nhất cho các implementation thực sự thay thế được nhau, kể cả **tenant scope, trạng thái không tìm thấy, lỗi hạ tầng và tác dụng phụ**.
- Dùng adapter, mapping, parameter object, result type, contract test và kế hoạch tương thích để giảm sự khác biệt phải xử lý ở caller.
- Nhận diện khi việc “thống nhất” tạo abstraction giả, làm mất thông tin hoặc thay đổi hành vi công khai ngoài ý định.
- Đề xuất quy trình refactoring có kiểm chứng thay vì chỉ dựa vào tên method hoặc số lượng tham số.

## 1. Inconsistent Interfaces là gì?

**Giao diện thiếu thống nhất** là tín hiệu thiết kế khi những thành phần cung cấp **cùng một năng lực theo một hợp đồng dự kiến chung** lại yêu cầu caller hiểu những quy ước khác nhau để sử dụng an toàn.

Ví dụ một ứng dụng có ba nơi tra cứu ghi danh:

```ts
// API A: không tìm thấy thì trả undefined.
findEnrollment(id: string): Enrollment | undefined;

// API B: không tìm thấy thì ném lỗi.
getEnrollment(options: {
  enrollmentId: string;
  tenantId: string;
}): Promise<Enrollment>;

// API C: trả HTTP response với mã trạng thái riêng.
requestEnrollment(
  tenantId: string,
  id: string
): Promise<{ status: number; body?: unknown }>;
```

Ba chữ ký trên **chưa chứng minh chúng phải được hợp nhất**. A có thể là in-memory repository nội bộ, B là application service có kiểm quyền, C là adapter tới vendor REST. Nhưng nếu application service kỳ vọng có thể **thay backend lưu trữ** mà không cần sửa hàng loạt nhánh xử lý, các khác biệt này có thể đã bị rò qua ranh giới không phù hợp.

### Không đồng nhất không tự động là lỗi

Một **POST tạo ghi danh** và một **GET xem ghi danh** không cần có cùng chữ ký. Một truy vấn `findById` và một command `requireById` có thể cố ý khác nhau: cái đầu trả `null`, cái sau báo lỗi vì đối tượng bắt buộc tồn tại.

Điều cần xác minh là:

> **Hai API có đang hứa cùng một điều cho cùng loại caller, cùng phạm vi và cùng điều kiện không?**

Nếu câu trả lời là không, ép chúng thành một interface có thể khiến thiết kế tệ hơn.

## 2. Bốn chiều đối chiếu cốt lõi

| Chiều | Câu hỏi | Dấu hiệu đáng nghi |
| --- | --- | --- |
| **Tên gọi** | Hai thao tác cùng nghĩa có tên và từ vựng nhất quán không? | `findById`, `getOne`, `readItem` không có quy ước về “không tìm thấy” |
| **Tham số** | Cùng một ý nghĩa có cùng thông tin bắt buộc, đơn vị, default và thứ tự không? | Một API cần tenant, API khác bỏ qua tenant; một nơi nhận giây, nơi kia nhận mili giây |
| **Kết quả** | Trả cùng dữ liệu, loại, nullability và cấu trúc lỗi không? | `null`, `undefined`, exception và HTTP 404 được caller xử lý bằng bốn nhánh khác |
| **Hợp đồng hành vi** | Cùng tiền điều kiện, quyền, tác dụng phụ, thứ tự, nhất quán và guarantee không? | Một lần đọc thuần túy, lần khác tự cập nhật `lastViewedAt`; một nguồn trả dữ liệu cache cũ |

Bốn chiều **liên quan nhưng không thay thế nhau**. Hai method có thể cùng tên `findById` và cùng trả `Promise<Enrollment | null>` nhưng một method lọc theo tenant còn method kia thì không. Khi ấy, giao diện **giống chữ ký mà khác hợp đồng** — nguy hiểm hơn sự khác tên dễ nhận thấy.

## 3. Bắt đầu từ trách nhiệm, không bắt đầu từ việc đổi tên

Trước khi so sánh, cần định nghĩa **năng lực đang được cung cấp**:

- **Tra cứu một ghi danh trong phạm vi tenant hiện tại.**
- **Tìm danh sách ghi danh theo bộ lọc có phân trang.**
- **Xác nhận ghi danh sau khi thanh toán được xác thực.**
- **Tạo ghi danh mới với khóa idempotency.**
- **Lấy snapshot lịch sử của một ghi danh tại một thời điểm.**

Đây là **năm thao tác khác nhau**. Dù chúng đều dùng dữ liệu `Enrollment`, kết hợp chúng vào `processEnrollment(data, options)` sẽ tạo một interface quá mơ hồ.

### Ví dụ các cặp dễ nhầm

| Cặp thao tác | Có thể cùng hợp đồng? | Cần phân biệt |
| --- | --- | --- |
| `lookupById` tại SQL và REST adapter | Có, nếu đều tra cứu cùng một khái niệm | Tenant scope, dữ liệu hiện hành, null và lỗi |
| `getById` và `requireById` | Không nhất thiết | “Không tìm thấy” là kết quả hợp lệ hay là lỗi |
| `save` và `upsert` | Không nhất thiết | Thêm mới, ghi đè, conflict và idempotency |
| `previewFee` và `chargeFee` | Không | Tính toán thuần túy so với thực hiện side effect |
| `list` và `streamAll` | Không nhất thiết | Phân trang, backpressure, thứ tự và thời điểm lỗi |
| `getCurrentPolicy` và `getPolicyAt(time)` | Không | Phiên bản hiện hành và chính sách lịch sử |
| `readEnrollment` và `recordEnrollmentView` | Không | Đọc với side effect cập nhật lượt xem |

**Một tiêu chí tốt:** nếu caller dùng hai thành phần như các implementation của **cùng một port** mà cần nhánh riêng theo loại backend, hãy điều tra sự thiếu thống nhất.

## 4. Ví dụ xuyên suốt: tra cứu ghi danh qua nhiều nguồn

Giả sử hệ thống học trực tuyến có một use case: học viên xem chi tiết ghi danh của mình. Có hai hạ tầng có thể cung cấp dữ liệu:

- **SQL repository** cho môi trường chính.
- **HTTP service** cho một môi trường tích hợp.

Để minh họa, ta chốt trước một **hợp đồng truy vấn cấp domain**:

1. Caller truyền `enrollmentId` và `tenantId` có nguồn đáng tin.
2. Nếu có bản ghi **thuộc tenant đó**, trả về một `Enrollment` chuẩn hóa.
3. Nếu không có bản ghi trong phạm vi tenant, trả về `null`.
4. Lỗi DB, HTTP timeout hoặc response không hợp lệ **không được biến thành `null`**.
5. Truy vấn **không làm thay đổi trạng thái ghi danh** theo nghĩa nghiệp vụ.
6. Status phải thuộc tập `PENDING`, `CONFIRMED` hoặc `CANCELLED`.
7. Không trả dữ liệu từ tenant khác, kể cả khi ID tồn tại ở nơi đó.
8. Kết quả là snapshot nhất quán theo khả năng của nguồn. **Không tự hứa giao dịch phân tán hoặc dữ liệu luôn mới nhất**.

Đây là hợp đồng **minh họa cho bài học**, không phải mô tả API thật của nền tảng. Những yêu cầu về xác thực, phân quyền và vòng đời dữ liệu cần được xác minh với hệ thống thực tế.

### Kiểu dữ liệu miền

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type Enrollment = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;

type EnrollmentLookup = Readonly<{
  enrollmentId: string;
  tenantId: string;
}>;
```

Từ đây, ta có thể đối chiếu các API hiện có với **cùng một ý nghĩa**, thay vì chỉ sửa chúng cho “trông giống nhau”.

## 5. Ba giao diện ban đầu không cùng quy ước

### 5.1. SQL repository: trả `undefined` và chỉ nhận ID

```ts
interface LegacySqlEnrollmentRepository {
  find(id: string): Promise<{
    enrollment_id: string;
    tenant_id: string;
    course_id: string;
    status_code: "P" | "C" | "X";
  } | undefined>;
}
```

Vấn đề cần điều tra:

- `find(id)` có lọc theo tenant của người dùng không?
- `undefined` biểu thị không tồn tại, thiếu quyền, query lỗi hay dữ liệu chưa load?
- Caller phải biết mã `P/C/X` của database.
- Nếu hai tenant có ID trùng hoặc hệ thống sau này thay chính sách ID, thiếu tenant trong tham số có thể làm tăng rủi ro.

### 5.2. REST client: nhận object nhưng ném lỗi khi 404

```ts
interface LegacyEnrollmentHttpClient {
  getEnrollment(input: {
    id: string;
    tenant: string;
  }): Promise<{
    enrollmentId: string;
    organizationId: string;
    course: { id: string };
    state: "waiting" | "active" | "cancelled";
  }>;
}
```

Client này có thể ném `HttpNotFoundError` khi HTTP 404, ném `HttpUnauthorizedError` khi 403 và ném lỗi kết nối khi timeout. Các lỗi đó **khác với `undefined`** từ SQL.

### 5.3. In-memory store: trả object mutable

```ts
class InMemoryEnrollmentStore {
  private readonly rows = new Map<string, Enrollment>();

  find(id: string): Enrollment | null {
    return this.rows.get(id) ?? null;
  }
}
```

Ở phiên bản rút gọn này, key chỉ là ID, không có tenant; object trong Map có thể được trả qua một tham chiếu dùng chung ở runtime. `Readonly` trong TypeScript **không tự đóng băng object** được lưu trong Map.

**Kết luận sơ bộ:** ba API có tên, tham số, kết quả và cả khả năng bảo vệ phạm vi dữ liệu khác nhau. Chúng chỉ trở thành một code smell thiết kế rõ rệt nếu **một lớp phía trên đang phải tự xử lý ba quy ước ấy cho cùng một use case**.

## 6. Ma trận đối chiếu trước khi refactoring

| Tiêu chí | SQL ban đầu | REST ban đầu | In-memory ban đầu | Hợp đồng mong muốn |
| --- | --- | --- | --- | --- |
| Tên method | `find` | `getEnrollment` | `find` | `findById` |
| Đầu vào | `id` | `{id, tenant}` | `id` | `{enrollmentId, tenantId}` |
| Tenant scope | Chưa rõ | Có tham số nhưng cần xác minh server | Không trong key | Bắt buộc |
| Kiểu kết quả | DB row | API payload | Domain object | `Enrollment` |
| Khi không tồn tại | `undefined` | Có thể ném 404 | `null` | `null` |
| Hạ tầng bị lỗi | DB exception | HTTP exception | Không áp dụng như mạng | Lỗi đọc riêng, **không phải null** |
| Status | `P/C/X` | `waiting/active/cancelled` | `PENDING/CONFIRMED/CANCELLED` | Enum domain |
| Tham chiếu mutable | Row/map có thể mutable | Payload có thể mutable | Object trong Map | Không lộ mutable shared state |
| Thời điểm dữ liệu | Theo transaction DB | Theo HTTP service/cache | Theo store hiện hành | Phải mô tả freshness/snapshot |
| Tác dụng phụ | Chưa xác minh | Chưa xác minh | Chưa rõ | Read-only về nghiệp vụ |

Bảng giúp **làm lộ phần chưa biết**. Đừng kết luận “REST đã lọc tenant” chỉ vì client truyền tenant; phải xem hợp đồng API và nguồn trả dữ liệu có thực sự cưỡng chế phạm vi đó không.

## 7. Thiết kế hợp đồng dùng chung có ý nghĩa

Một **port tra cứu** nên diễn đạt đúng năng lực:

```ts
interface EnrollmentReader {
  findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null>;
}
```

Hợp đồng nhỏ, nhưng muốn dùng được để thay thế implementation, ta cần xác định **ngữ nghĩa ngoài chữ ký**.

### Tiền điều kiện (preconditions)

- `enrollmentId` và `tenantId` hợp lệ, không rỗng, đúng định dạng nếu domain quy định.
- `tenantId` lấy từ ngữ cảnh đã xác thực/ủy quyền ở tầng có thẩm quyền.
- Mọi implementation phải kiểm tra phạm vi tenant khi truy vấn dữ liệu.
- Caller hiểu đây là **truy vấn một bản ghi hiện hành trong phạm vi được cấp**, không phải truy vấn lịch sử.

### Hậu điều kiện (postconditions)

- `Enrollment` trả về có `id === query.enrollmentId` và `tenantId === query.tenantId`.
- `status` được chuẩn hóa sang kiểu domain.
- Nếu không tìm thấy trong phạm vi đó, kết quả đúng là `null`.
- Lỗi giao tiếp, dữ liệu sai schema hoặc lỗi mapping **không được âm thầm đổi thành `null`**.
- Truy vấn không xác nhận, hủy hoặc sửa ghi danh.

### Phần contract cần nêu ngoài type

- Kiểm quyền thực hiện trước hay sau khi tra cứu? Lỗi nào được công bố cho người dùng?
- Timeout và cancellation được xử lý ở đâu?
- Kết quả có thể cũ tới mức nào? Có cache không?
- Dữ liệu được tạo snapshot ở thời điểm nào?
- Lỗi được phân loại như thế nào để caller có thể retry an toàn?
- Có cam kết thứ tự hoặc tính nguyên tử nào không? Với truy vấn một bản ghi, thông thường **không có pagination**, nhưng vẫn phải xét trạng thái thay đổi đồng thời.

**Interface chỉ mô tả hình dạng. Contract định nghĩa điều gì caller được quyền tin.**

## 8. Đặt tên: từ vựng giúp caller hiểu kỳ vọng

Tên method cần phản ánh **hành động và chính sách không tìm thấy**, nhưng các quy ước là nội bộ từng tổ chức chứ không phải chuẩn phổ quát.

| Tên thường gặp | Kỳ vọng có thể suy ra | Điều cần ghi rõ |
| --- | --- | --- |
| `findById` | Không tìm thấy là trường hợp bình thường | Trả `null`, `undefined` hay Result? |
| `getById` | Có thể được hiểu là phải tồn tại | Trả nullable hay ném NotFound? |
| `requireById` | Thiếu dữ liệu là lỗi theo hợp đồng | Exception nào? Điều kiện nào? |
| `loadById` | Nạp dữ liệu từ nguồn ngoài hoặc chậm | Async, lỗi I/O, caching? |
| `listByCourse` | Nhiều kết quả | Pagination, sort, filter và quyền |
| `search` | Tìm theo tiêu chí | Ranking, index, eventual consistency |
| `resolve` | Có thể phải tổng hợp nhiều nguồn | Fallback, conflict và nguồn sự thật |
| `create` | Tạo bản ghi mới | Idempotency, duplicate, side effect |

**Chọn một quy ước nhất quán trong một module, tài liệu hóa nó và áp dụng có mục đích.** Không đổi `find` thành `get` nếu vẫn trả `null` nhưng mọi caller đang hiểu `get` là bắt buộc có dữ liệu.

### Tên khác có thể là chủ đích

`findById` ở repository và `requireEnrollment` ở application service có thể khác nhau đúng cách: service áp dụng chính sách nghiệp vụ rằng một lệnh không thể tiếp tục nếu ghi danh không tồn tại. **Không gộp chúng chỉ để có chung động từ.**

## 9. Tham số: không chỉ là tên và thứ tự

Một ví dụ thiếu thống nhất:

```ts
find(id: string, tenantId: string);
findForTenant(tenantId: string, id: string);
find(options: { tenant?: string; id: string });
```

Cả ba có thể nhận giá trị cùng kiểu `string`, nhưng thứ tự khác nhau. Đây là nguồn bug khó thấy, nhất là khi call site là:

```ts
find("TENANT-A", "ENROLLMENT-7");
```

TypeScript không biết giá trị nào là tenant và giá trị nào là enrollment nếu đều là `string`.

### Parameter object cho một hợp đồng có ý nghĩa

```ts
type EnrollmentLookup = Readonly<{
  enrollmentId: string;
  tenantId: string;
}>;

reader.findById({
  enrollmentId: "ENROLLMENT-7",
  tenantId: trustedTenantId
});
```

Lợi ích:

- Tên field hiển thị ngay tại call site.
- Khó vô tình tráo thứ tự hai chuỗi.
- Có thể kiểm schema thống nhất tại một ranh giới.
- Giảm việc mỗi adapter nhận các tham số theo một thứ tự khác.

**Nhưng parameter object không tự bảo vệ quyền truy cập.** Nếu `trustedTenantId` được lấy từ input tùy ý của client, object đẹp hơn vẫn không an toàn.

### Những yếu tố tham số còn phải đối chiếu

- **Bắt buộc hay tùy chọn:** `tenantId?` có được phép không? Điều gì xảy ra nếu thiếu?
- **Default:** `status = "ACTIVE"` có đồng nghĩa một API khác mặc định tất cả trạng thái không?
- **Đơn vị:** `expiresAtSeconds` so với `expiresAtUtcMs`.
- **Định dạng:** UUID, slug, số ID hay composite key.
- **Mutability:** callback có sửa object đầu vào không?
- **Danh tính:** `userId` của người được xem khác `viewerId` của người yêu cầu.
- **Thời gian:** `now` được truyền từ clock nào, snapshot nào?
- **Pagination:** `pageNumber` và `offset` không thể đổi chỗ chỉ bằng đổi tên.

Một API nhận nhiều tham số không tự động cần parameter object. Chỉ nên gom khi các trường tạo thành **một khái niệm dùng chung có nghĩa** và tránh thứ tự/đơn vị sai, không tạo “God Options” chứa mọi tùy chọn tương lai.

## 10. Kết quả: trả giá trị giống nhau không đồng nghĩa cùng nghĩa

Một nhóm API có thể trả:

```ts
Enrollment | undefined;
Promise<Enrollment | null>;
Promise<Result<Enrollment, EnrollmentError>>;
Promise<HttpResponse<EnrollmentPayload>>;
```

Đây là các **hợp đồng kết quả khác nhau**. Quyết định chuẩn hóa phải trả lời:

- Khi không tìm thấy, đây là **kết quả hợp lệ** hay **lỗi**?
- Khi bị từ chối truy cập, có tiết lộ sự tồn tại của bản ghi không?
- Lỗi mạng có bị nhầm thành “không có dữ liệu” không?
- Payload có thể thiếu trường hợp lệ theo version nào?
- Kết quả có snapshot hay object mutable do repository sở hữu?
- Client có cần phân biệt “không tìm thấy” và “chưa được đồng bộ tới cache” không?

### Một lựa chọn hợp đồng cụ thể

Đối với `EnrollmentReader.findById` trong bài:

- **Tìm thấy:** trả `Enrollment` hợp lệ.
- **Không tìm thấy trong tenant đã được cấp:** trả `null`.
- **Không có quyền truy vấn tenant:** ứng dụng chặn trước hoặc trả lỗi truy cập theo hợp đồng; **không tin tham số client để vượt kiểm quyền**.
- **Lỗi hạ tầng:** ném `EnrollmentReadError` hoặc lỗi chuyên biệt rõ; **không trả `null`**.
- **Payload sai:** lỗi dữ liệu/contract, không tự tạo Enrollment trống.

Đây là **một phương án**, không phải quy tắc “mọi find đều trả null”. Các hệ thống có thể dùng `Result` thay exception nếu áp dụng nhất quán và caller hiểu rõ.

## 11. Lỗi phải là một phần của hợp đồng

Hai implementation cùng trả `Promise<Enrollment | null>` vẫn không thay thế được nếu:

- SQL khi mất kết nối ném một exception thô khó phân loại.
- REST biến mọi response không phải 200 thành `null`.
- Cache im lặng trả dữ liệu cũ khi nguồn lỗi.
- In-memory tự ném `Error("Not found")` thay vì trả `null`.

Điểm nguy hiểm nhất là **che giấu khác biệt có ảnh hưởng nghiệp vụ**.

### Phân loại lỗi minh họa

```ts
class EnrollmentReadError extends Error {
  constructor(
    readonly code:
      | "DATA_SOURCE_UNAVAILABLE"
      | "INVALID_DATA"
      | "UNEXPECTED_RESPONSE",
    message: string
  ) {
    super(message);
    this.name = "EnrollmentReadError";
  }
}
```

Một adapter có thể chuẩn hóa lỗi **trong phạm vi được phép**:

- Timeout/connection lost → `DATA_SOURCE_UNAVAILABLE`.
- Response thiếu field bắt buộc → `INVALID_DATA` hoặc `UNEXPECTED_RESPONSE`.
- Không có bản ghi → `null`, **không phải** lỗi kết nối.
- Bị cấm xem tenant → được xử lý theo chính sách authorization của application boundary.

**Cẩn trọng:** lỗi HTTP 404 từ một API có thể biểu thị endpoint không tồn tại, resource bị ẩn vì quyền, hoặc ID không có. Không được tự động chuyển **mọi 404** thành `null` nếu chưa biết hợp đồng của endpoint.

## 12. Chuẩn hóa một SQL adapter tại ranh giới

Ví dụ TypeScript dùng một repository SQL đã biết cách tra cứu theo **cả ID và tenant**.

```ts
type DbEnrollmentRow = Readonly<{
  enrollment_id: string;
  tenant_id: string;
  course_id: string;
  status_code: "P" | "C" | "X";
}>;

interface SqlEnrollmentQueries {
  selectByIdAndTenant(
    enrollmentId: string,
    tenantId: string
  ): Promise<DbEnrollmentRow | null>;
}

function mapSqlStatus(
  status: DbEnrollmentRow["status_code"]
): EnrollmentStatus {
  switch (status) {
    case "P": return "PENDING";
    case "C": return "CONFIRMED";
    case "X": return "CANCELLED";
  }
}

class SqlEnrollmentReader implements EnrollmentReader {
  constructor(private readonly queries: SqlEnrollmentQueries) {}

  async findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null> {
    let row: DbEnrollmentRow | null;

    try {
      row = await this.queries.selectByIdAndTenant(
        query.enrollmentId,
        query.tenantId
      );
    } catch {
      throw new EnrollmentReadError(
        "DATA_SOURCE_UNAVAILABLE",
        "Enrollment lookup failed"
      );
    }

    if (row === null) {
      return null;
    }

    if (
      row.enrollment_id !== query.enrollmentId
      || row.tenant_id !== query.tenantId
    ) {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Row does not match lookup scope"
      );
    }

    return {
      id: row.enrollment_id,
      tenantId: row.tenant_id,
      courseId: row.course_id,
      status: mapSqlStatus(row.status_code)
    };
  }
}
```

Điểm chính:

- Caller chỉ cần `findById(query)` và không biết mã trạng thái DB.
- Điều kiện tenant là một phần của query hạ tầng; không chỉ lọc bằng UI.
- Adapter tạo object domain mới thay vì trả nguyên row mutable.
- Lỗi DB không bị biến thành “không tìm thấy”.

**Giới hạn mã minh họa:** `SqlEnrollmentQueries` là hợp đồng giả định, không có implementation SQL thật. Một hệ thống thực cần ràng buộc schema, validation dữ liệu runtime, transaction/isolation và phân loại lỗi DB chính xác hơn thay vì gộp mọi exception thành mất nguồn. Nếu status ở DB có mã ngoài tập `P/C/X`, phải kiểm dữ liệu từ DB trước khi coi nó hợp lệ.

## 13. Chuẩn hóa REST adapter mà không che giấu HTTP semantics

REST client nên **giữ chi tiết HTTP ở tầng adapter** nếu domain chỉ cần năng lực tra cứu.

```ts
type HttpEnrollmentPayload = Readonly<{
  enrollmentId: string;
  organizationId: string;
  courseId: string;
  state: "waiting" | "active" | "cancelled";
}>;

type EnrollmentHttpResponse = Readonly<{
  status: number;
  body?: unknown;
}>;

interface EnrollmentHttpGateway {
  requestEnrollment(
    query: EnrollmentLookup
  ): Promise<EnrollmentHttpResponse>;
}

// Pseudocode contract: phải parse và validate dữ liệu JSON ở runtime.
declare function parseEnrollmentPayload(
  body: unknown
): HttpEnrollmentPayload;

function mapHttpStatus(
  status: HttpEnrollmentPayload["state"]
): EnrollmentStatus {
  switch (status) {
    case "waiting": return "PENDING";
    case "active": return "CONFIRMED";
    case "cancelled": return "CANCELLED";
  }
}

class HttpEnrollmentReader implements EnrollmentReader {
  constructor(private readonly gateway: EnrollmentHttpGateway) {}

  async findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null> {
    let response: EnrollmentHttpResponse;

    try {
      response = await this.gateway.requestEnrollment(query);
    } catch {
      throw new EnrollmentReadError(
        "DATA_SOURCE_UNAVAILABLE",
        "Remote enrollment service unavailable"
      );
    }

    // Chỉ chuyển 404 khi hợp đồng endpoint xác nhận ý nghĩa này.
    if (response.status === 404) {
      return null;
    }

    if (response.status !== 200) {
      throw new EnrollmentReadError(
        "UNEXPECTED_RESPONSE",
        "Remote enrollment lookup failed"
      );
    }

    let payload: HttpEnrollmentPayload;
    try {
      payload = parseEnrollmentPayload(response.body);
    } catch {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Malformed enrollment payload"
      );
    }

    if (
      payload.enrollmentId !== query.enrollmentId
      || payload.organizationId !== query.tenantId
    ) {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Remote payload does not match tenant and ID"
      );
    }

    return {
      id: payload.enrollmentId,
      tenantId: payload.organizationId,
      courseId: payload.courseId,
      status: mapHttpStatus(payload.state)
    };
  }
}
```

**Lưu ý quan trọng:** đây là ví dụ **sau khi đã xác minh contract của endpoint**. Nếu 403 là lỗi quyền, nếu 404 được dùng để che ID thuộc tenant khác, hoặc nếu status 204 có nghĩa hợp lệ, adapter phải tuân thủ hợp đồng đó. Không có một mapping HTTP-to-domain duy nhất cho mọi dịch vụ.

Việc parse runtime ở `parseEnrollmentPayload` là **yêu cầu thiết kế**, chưa có mã triển khai cụ thể trong ví dụ. Không thể bỏ bước này chỉ vì TypeScript khai báo `HttpEnrollmentPayload`.

## 14. Những bất biến được chia sẻ nhưng không đặt vào một “God Adapter”

Một ranh giới adapter có ích khi nó chuyển đổi:

- Tên field hạ tầng thành tên field domain.
- Kiểu/trạng thái bên ngoài sang enum đã xác nhận.
- Không tìm thấy theo nguồn sang một kết quả domain nhất quán.
- Lỗi hạ tầng sang phân loại đủ để caller xử lý.
- Snapshot mutable sang giá trị trả về phù hợp ownership.

Nhưng adapter **không nên thay application service tự quyết định toàn bộ quyền nghiệp vụ**. Ví dụ:

```ts
type AuthorizedViewer = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

interface EnrollmentAuthorization {
  canReadTenant(
    viewer: AuthorizedViewer,
    tenantId: string
  ): Promise<boolean>;
}
```

Đây là **một ranh giới quyền riêng**, không phải thứ mà mọi SQL/REST adapter buộc phải triển khai theo cách của riêng mình.

Một application service có thể:

```ts
async function findVisibleEnrollment(
  viewer: AuthorizedViewer,
  enrollmentId: string,
  reader: EnrollmentReader,
  authorization: EnrollmentAuthorization
): Promise<Enrollment | null> {
  const allowed = await authorization.canReadTenant(
    viewer,
    viewer.tenantId
  );

  if (!allowed) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  return reader.findById({
    enrollmentId,
    tenantId: viewer.tenantId
  });
}
```

Trong ví dụ, tenant đến từ **ngữ cảnh viewer đáng tin**, không nhận trực tiếp từ một field người dùng gửi. Mô hình quyền thực tế có thể phải kiểm chủ sở hữu ghi danh và khóa học, không chỉ tenant. **Không dùng đoạn mã rút gọn này làm hệ thống phân quyền production.**

Điểm chính: **chuẩn hóa interface backend** và **xác thực quyền sử dụng use case** là hai trách nhiệm khác nhau. Cố gom chúng vì “mọi method phải giống nhau” có thể tạo coupling và làm mờ ranh giới an ninh.

## 15. Hợp đồng hành vi quan trọng hơn chữ ký TypeScript

Hai adapter có cùng interface:

```ts
findById(query: EnrollmentLookup): Promise<Enrollment | null>;
```

vẫn có thể khác nhau đáng kể:

| Hành vi | Adapter A | Adapter B | Có thực sự thay thế được? |
| --- | --- | --- | --- |
| Không tìm thấy | `null` | `null` | Có, với điều kiện cùng phạm vi |
| Bản ghi tenant khác | `null` | Trả bản ghi | **Không**, vi phạm scope |
| Mất kết nối | Ném lỗi đọc | `null` | **Không**, che lỗi hạ tầng |
| Status mới chưa biết | Báo invalid data | Tự đổi sang PENDING | **Không**, đổi nghĩa dữ liệu |
| Kết quả cache | Dữ liệu hiện hành | Dữ liệu có thể chậm 10 phút | Cần quyết định freshness contract |
| Side effect | Không ghi nghiệp vụ | Cập nhật `lastViewedAt` | Cần quyết định read-only contract |
| Đối tượng trả về | Bản sao | Tham chiếu mutable nội bộ | Có thể khác nếu caller mutate |
| Lỗi timeout | Có giới hạn | Treo vô hạn | Khác yêu cầu vận hành |

Đây là tinh thần **khả năng thay thế (substitutability)**: caller phải có thể dùng implementation khác mà **không đổi những giả định đã được hợp đồng bảo đảm**. Không đủ khi compiler chấp nhận cùng một interface.

## 16. Bản đồ hợp đồng: tiền điều kiện, hậu điều kiện, bất biến và side effect

Để review một API, có thể ghi:

| Mục | Nội dung ví dụ |
| --- | --- |
| **Tên năng lực** | Tra cứu một ghi danh theo ID và tenant |
| **Precondition** | ID/tenant hợp lệ; tenant đã được xác thực |
| **Postcondition tìm thấy** | ID/tenant khớp, status hợp lệ, trả domain snapshot |
| **Postcondition không thấy** | `null` nếu không có bản ghi trong phạm vi cho phép |
| **Invariant** | Không trả dữ liệu thuộc tenant khác |
| **Side effect** | Không đổi trạng thái ghi danh; metrics/log có kiểm soát vẫn có thể có |
| **Error semantics** | Lỗi hạ tầng khác với dữ liệu không tồn tại |
| **Time semantics** | Định nghĩa độ mới, cache, retry, timeout theo yêu cầu |
| **Ordering** | Không áp dụng cho một bản ghi; nếu chuyển sang list phải bổ sung |
| **Version** | Schema/trạng thái được hỗ trợ và cách xử lý khi mở rộng |
| **Idempotency** | Đọc lặp không tạo thay đổi nghiệp vụ |
| **Security** | Xác thực, phân quyền và tránh lộ sự tồn tại của dữ liệu ngoài phạm vi |

### Không tự trộn lỗi kỹ thuật với trạng thái nghiệp vụ

Ví dụ, nếu một học viên không tìm thấy ghi danh, API có thể trả `404`. Nhưng nếu **database timeout**, API không nên âm thầm trả `404` như thể không có ghi danh: điều này có thể khiến client thử tạo lại, sinh dữ liệu trùng hoặc hiểu nhầm quyền truy cập.

**Một hợp đồng rõ ràng giúp caller không phải đoán lỗi.**

## 17. Khi so sánh kết quả, hãy kiểm “đúng nghĩa” chứ không chỉ “đúng kiểu”

Một số thay đổi tưởng là chuẩn hóa nhưng thực ra thay nghĩa:

### 17.1. `null` và mảng rỗng

Một API trả `null` cho “chưa tải danh sách”, API khác trả `[]` cho “đã tải, không có phần tử”. Nếu gộp thành `[]`, caller **mất khả năng phân biệt trạng thái chưa tải** với không có dữ liệu.

### 17.2. `false` và lỗi không có quyền

`canAccess()` trả `false` có thể nghĩa là **đủ dữ liệu nhưng không đủ điều kiện**. Nếu nguồn quyền đang lỗi, tự trả `false` có thể an toàn theo nguyên tắc fail-closed trong một số biên, nhưng phải có logging/error contract riêng. Không làm sai thông tin vận hành chỉ để có kiểu boolean thống nhất.

### 17.3. Kết quả đơn và kết quả danh sách

`getLatestEnrollment()` và `listEnrollments()` không thể chỉ đổi tên cho đồng nhất: thứ tự, phân trang, sự thiếu ổn định theo thời gian và các giá trị trùng nhau là những phần của hợp đồng riêng.

### 17.4. Kết quả thành công nhưng stale

Một cache trả enrollment đã `CONFIRMED` từ snapshot cũ trong khi nguồn hiện tại là `CANCELLED`. Nếu use case kiểm quyền, sự khác biệt về độ mới **có thể là lỗi nghiệp vụ**. Không coi cache và DB tương đương chỉ vì cùng trả `Enrollment`.

### 17.5. Response trả object hay tham chiếu mutable

Một implementation mới trả lại object có thể bị caller sửa rồi ảnh hưởng các lần đọc sau. Kết quả “bằng nhau” về giá trị lúc nhận không bảo đảm **ownership giống nhau**. Cần xác định snapshot, copy, lifecycle và điều kiện mutate.

## 18. Thống nhất đồng bộ/bất đồng bộ và stream một cách có mục đích

Một backend in-memory có thể thực hiện truy vấn đồng bộ, trong khi SQL/REST bất đồng bộ. Port chung có thể lựa chọn:

```ts
interface EnrollmentReader {
  findById(query: EnrollmentLookup): Promise<Enrollment | null>;
}
```

Đây là cách **đưa lời gọi qua cùng hợp đồng async** ở mức use case; implementation in-memory có thể trả `Promise.resolve(result)` hoặc method `async`. Caller không cần biết nguồn là DB hay memory.

Nhưng **đưa `async` lên interface không miễn trừ** việc xác định timeout, cancellation, retry và lỗi.

### Không ép streaming vào hợp đồng list một cách máy móc

```ts
listByCourse(
  courseId: string
): Promise<readonly Enrollment[]>;

streamByCourse(
  courseId: string
): AsyncIterable<Enrollment>;
```

Hai API này khác nhau ở:

- Bộ nhớ và cách tiêu thụ.
- Khi nào lỗi xảy ra.
- Có thể duyệt lại không.
- Backpressure và cleanup.
- Thứ tự và snapshot dữ liệu.
- Khả năng dừng sớm.

Nếu caller cần toàn bộ kết quả để render một trang nhỏ, list có thể phù hợp. Nếu job cần xử lý hàng triệu dòng, streaming có thể là năng lực khác **được đặt tên khác**, không phải một interface “thiếu thống nhất”.

## 19. Side effect: query và command không được gộp chỉ vì cùng dữ liệu

Ví dụ hai method:

```ts
previewEnrollmentFee(input): Promise<FeePreview>;
chargeEnrollment(input): Promise<ChargeReceipt>;
```

Dù cùng nhận ID khóa học và hạng học viên, chúng có **hợp đồng rất khác**:

- `preview` tính giá; có thể được gọi nhiều lần.
- `charge` có tác dụng phụ, cần idempotency, quyền, transaction và kiểm kết quả gateway.

Nếu “chuẩn hóa interface” thành:

```ts
processEnrollment(input, mode): Promise<unknown>;
```

ta có thể làm mờ sự khác nhau giữa tính toán và thu tiền, gia tăng rủi ro gọi nhầm hoặc mất xử lý lỗi.

**Nhất quán tốt không có nghĩa các method phải có cùng số tham số hoặc cùng kiểu trả về.** Nó có nghĩa những method **hứa cùng điều** phải giữ cùng quy ước. Các method khác hợp đồng nên thể hiện rõ khác biệt.

### Cách đặt tên giúp tránh nhầm

- `calculateFee`: trả kết quả tính, không ghi giao dịch.
- `reserveSeat`: thực hiện giữ chỗ có side effect.
- `confirmEnrollment`: chuyển trạng thái theo điều kiện.
- `findEnrollment`: truy vấn, không thay đổi trạng thái nghiệp vụ.
- `getEnrollmentAtVersion`: truy vấn theo version lịch sử, không đồng nhất với “hiện tại”.

## 20. Contract test: chạy cùng bộ ca trên nhiều implementation

Sau khi thống nhất port, **unit test từng class không đủ** nếu mỗi nhóm tự viết test theo giả định của mình. Một cách hữu ích là xây dựng **contract test dùng chung**.

### 20.1. Bộ fixture minh họa

```ts
type EnrollmentReaderFixture = {
  reader: EnrollmentReader;
  seed(items: readonly Enrollment[]): Promise<void>;
  close(): Promise<void>;
};

// Mỗi adapter có thể cung cấp factory riêng dùng DB test,
// mock HTTP server hoặc store trong bộ nhớ.
type MakeFixture = () => Promise<EnrollmentReaderFixture>;
```

### 20.2. Chạy test hợp đồng chung

```ts
// Pseudocode phong cách Jest/Vitest.
function enrollmentReaderContract(makeFixture: MakeFixture) {
  describe("EnrollmentReader contract", () => {
    let fixture: EnrollmentReaderFixture;

    beforeEach(async () => {
      fixture = await makeFixture();
      await fixture.seed([
        {
          id: "E-1",
          tenantId: "T-A",
          courseId: "C-1",
          status: "CONFIRMED"
        },
        {
          id: "E-2",
          tenantId: "T-B",
          courseId: "C-2",
          status: "PENDING"
        }
      ]);
    });

    afterEach(async () => {
      await fixture.close();
    });

    test("đọc đúng bản ghi cùng tenant", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-1",
        tenantId: "T-A"
      });

      expect(result).toEqual({
        id: "E-1",
        tenantId: "T-A",
        courseId: "C-1",
        status: "CONFIRMED"
      });
    });

    test("không nhìn thấy bản ghi thuộc tenant khác", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-1",
        tenantId: "T-B"
      });

      expect(result).toBeNull();
    });

    test("không tìm thấy thì trả null", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-NOT-FOUND",
        tenantId: "T-A"
      });

      expect(result).toBeNull();
    });
  });
}
```

Mỗi adapter gọi chung bộ test với một `makeFixture` riêng. **Test này giả định một contract đã chốt**, không tự quyết định được dữ liệu nào nên hợp lệ.

### 20.3. Những ca cần thêm ngoài ví dụ

- Hệ thống ngoài trả sai `tenantId` hoặc `enrollmentId`.
- Trạng thái ngoài contract hoặc thiếu trường bắt buộc.
- SQL/HTTP timeout, connection lost.
- HTTP 404 đúng nghĩa không tìm thấy và 403 đúng nghĩa từ chối.
- Kết quả không bị thay đổi ngoài ý định qua shared reference.
- Nguồn dữ liệu được cập nhật giữa hai lần đọc, nếu có freshness requirement.
- Cấu hình adapter sai, service lỗi trả 500 nhưng không bị biến thành `null`.
- Đồng thời và retry khi dữ liệu có thể đổi trạng thái.
- Contract về authorization ở **tầng có thẩm quyền** và điều kiện không lộ dữ liệu giữa tenant.

**Không dùng test giả để chứng minh behavior production**. In-memory fake có thể pass trong khi SQL query thật quên điều kiện tenant; cần test tích hợp với nguồn thực tế tương ứng.

## 21. Characterization test trước khi “chuẩn hóa”

Nếu API cũ đã có caller bên ngoài, việc đổi `undefined` thành `null` hoặc đổi exception là **thay đổi hành vi công khai**, không chỉ thay tên method.

Trước khi refactor:

1. Ghi lại những call site đang xử lý `undefined`, `null`, `404` hoặc exception.
2. Xác định client ngoài repository và version của API/SDK.
3. Ghi lại thứ tự tham số, default và validation.
4. Đánh dấu các side effect hiện có, kể cả audit/log và cache.
5. Viết characterization test cho **hành vi hiện tại**.
6. Viết **contract test mới** cho hành vi mong muốn đã được duyệt.
7. Tách rõ sự khác nhau là **bug fix**, **breaking change** hay **thay đổi cấu trúc thuần túy**.

### Ví dụ về thay đổi không được gọi là “chỉ refactor”

```ts
// API cũ: khi thiếu ID, ném Error.
await requireEnrollment("E-404");

// API mới: khi thiếu ID, trả null.
await reader.findById({
  enrollmentId: "E-404",
  tenantId: "T-A"
});
```

Hai API có thể cùng hợp lý, nhưng **caller của API cũ dựa vào exception** có thể bị phá nếu đổi mà không có lớp tương thích.

Một cách chuyển đổi là giữ `requireEnrollment`:

```ts
async function requireEnrollment(
  reader: EnrollmentReader,
  query: EnrollmentLookup
): Promise<Enrollment> {
  const enrollment = await reader.findById(query);

  if (enrollment === null) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }
  return enrollment;
}
```

Hàm này **không hẳn là Middle Man vô ích**: nó áp dụng một **hợp đồng khác có ý nghĩa** — ghi danh bắt buộc phải tồn tại. Nhưng phải xem lỗi được ném có tương thích với hợp đồng cũ hay không, thay vì luôn dùng một `Error` mới như ví dụ rút gọn.

## 22. Chọn kỹ thuật refactoring theo nguyên nhân

| Dấu hiệu đã kiểm chứng | Kỹ thuật có thể phù hợp | Rủi ro |
| --- | --- | --- |
| Cùng tra cứu nhưng tên method khác nhau vô lý | **Rename Method**, chuẩn hóa từ vựng | Client công khai, versioning |
| Thứ tự tham số khó nhớ; cùng khái niệm | **Introduce Parameter Object** | God Options, default bị đổi |
| SQL/HTTP trả cấu trúc khác cho cùng domain port | **Adapter/Mapper** | Mất thông tin khi mapping |
| `undefined`/`null`/404 khác nhau ở cùng năng lực | **Normalize Result/Failure Semantics** | Che lỗi hạ tầng, breaking change |
| Một lớp thêm side effect ngoài hợp đồng đọc | **Separate Query from Modifier** | Thay đổi workflow, logging và observability |
| Hai biến thể thực sự cùng năng lực | **Extract Interface/Port** | Tổng quát hóa sớm nếu không có nhu cầu |
| Các class có method tương tự nhưng hành vi khác | **Giữ các interface riêng** hoặc đặt tên khác rõ hơn | Ép gộp làm sai ngữ nghĩa |
| API được dùng rộng nhưng không nhất quán | **Facade tương thích** có owner và deprecation | Tạo Middle Man vĩnh viễn |
| Một method chấp nhận nhiều cờ thay đổi hành vi | **Replace Flag Argument / Split Method** | Phải xác minh tổ hợp đang hỗ trợ |
| Một call site liên tục chọn adapter theo kiểu | **Dependency Injection/Polymorphism** khi có contract thật | Factory/registry phức tạp không cần thiết |

**Không cần thực hiện tất cả.** Chỉ chọn bước nhỏ nhất làm ranh giới rõ hơn và có test đủ bảo vệ.

## 23. Nguy cơ của “giao diện đồng nhất bằng mọi giá”

### 23.1. Interface quá rộng

```ts
interface UniversalEnrollmentGateway {
  findById(...args: unknown[]): Promise<unknown>;
  create(...args: unknown[]): Promise<unknown>;
  charge(...args: unknown[]): Promise<unknown>;
  export(...args: unknown[]): Promise<unknown>;
}
```

Nếu một implementation không hỗ trợ `charge` nhưng vẫn phải cài method ném `UNSUPPORTED`, giao diện đã mất tính thay thế. Nó có thể vi phạm **Interface Segregation Principle** và làm tăng số trạng thái lỗi.

### 23.2. Optional parameter che những năng lực khác nhau

```ts
getEnrollment({
  id,
  tenantId,
  includeHistory: true,
  useCache: false,
  createIfMissing: true,
  throwIfMissing: false
});
```

Một thao tác tra cứu giờ còn có thể tạo dữ liệu. Tổ hợp cờ cần hợp đồng phức tạp, dễ bị gọi nhầm. Nên xem có cần tách `find`, `require`, `create` và `findHistory` theo nghĩa vụ khác nhau không.

### 23.3. Mapping làm mất thông tin

Nếu API nguồn có `SUSPENDED` nhưng domain enum chưa có trạng thái ấy, đừng tự chuyển thành `PENDING` chỉ để thỏa union. Có thể phải **mở rộng domain contract có version**, hoặc báo lỗi dữ liệu không tương thích theo chính sách.

### 23.4. Kết quả mặc định giả

Nếu backend bị timeout mà adapter trả object rỗng, caller có thể coi đó là ghi danh hợp lệ. Một interface đẹp hơn nhưng mất khả năng phân biệt **không có dữ liệu** với **không thể đọc dữ liệu** là một bước lùi.

### 23.5. Dùng chung tên nhưng không chung nghĩa

Một API `cancel` trong đặt lịch có thể hủy chỗ chưa thanh toán, trong thanh toán có thể phát sinh hoàn tiền. Nếu cứ đặt cùng signature `cancel(id)`, caller dễ nhầm mức tác dụng phụ và điều kiện hợp lệ.

### 23.6. Ép mọi API thành Promise

Tạo `Promise` cho hàm số học thuần túy không giải quyết inconsistency nếu nó **không thuộc cùng năng lực** với truy vấn I/O. Chỉ chuẩn hóa async khi nó phục vụ ranh giới thực.

### 23.7. Che khác biệt bảo mật

Hai backend có cơ chế phân quyền khác nhau không thể được coi là thay thế an toàn chỉ bằng mapping field. Các điều kiện authorization và phạm vi dữ liệu phải được kiểm ở **đúng boundary**.

### 23.8. Không quan tâm hợp đồng công khai cũ

Một method có tên “xấu” nhưng được dùng bởi nhiều SDK có thể phải giữ alias trong giai đoạn tương thích. Đổi tên là việc dễ ở code, nhưng khó ở hệ sinh thái consumer.

## 24. Chỉ số nào giúp phát hiện interface thiếu thống nhất?

| Tín hiệu | Có thể cho thấy | Giới hạn |
| --- | --- | --- |
| Số tên khác nhau cho cùng operation | Từ vựng phân tán | Có thể là các operation khác nhau thật |
| Số overload/flag của một method | Trường hợp sử dụng đang lẫn | Đôi khi là khả năng cần thiết |
| Số nhánh `if (backendType)` ở caller | Caller biết khác biệt của adapter | Có thể là routing nghiệp vụ có chủ đích |
| Số kiểu lỗi caller phải bắt riêng | Kết quả/lỗi chưa chuẩn hóa | Có khi caller thật sự cần phân biệt |
| Số phép mapping lặp | Kiến thức schema ngoài domain bị phân tán | Mapper riêng đôi khi cần cho từng biên |
| Số bug do đảo thứ tự tham số | Hợp đồng đầu vào thiếu rõ | Cần xác nhận root cause |
| Số lần đổi API làm sửa nhiều module | Shotgun Surgery qua interface | Breaking change có thể vốn cần thiết |
| Số test case phải viết lại cho mỗi adapter | Thiếu contract test chung | Backend có kiểm thử riêng hợp lệ |
| Lỗi phân tách tenant hoặc dữ liệu stale | Vi phạm hành vi quan trọng | Không suy nguyên nhân chỉ từ chữ ký |
| Số shim tương thích tồn tại lâu | Có nợ API | Shim có thể là hợp đồng được duy trì có chủ đích |

**Không có ngưỡng phổ quát** kiểu “hai method cùng tên khác tham số là smell” hoặc “ba API giống nhau phải tạo interface”. Mỗi chỉ số chỉ giúp chọn nơi điều tra.

### Bằng chứng quan trọng nhất

Một bug thật như “SQL trả `undefined` nhưng HTTP adapter trả `null` nên controller bỏ qua trường hợp thiếu” thường đáng chú ý hơn một chênh lệch phong cách đặt tên không gây vấn đề.

Một thay đổi sản phẩm thêm trạng thái mới khiến phải sửa các mapper rải rác ở năm module là bằng chứng **thay đổi lan truyền**. Nếu mỗi mapper ở một trust boundary riêng với contract khác nhau, thay đổi đó có thể vẫn hợp lý; cần đọc ngữ cảnh thay vì đếm file.

## 25. Liên hệ với các code smell khác

| Code smell | Cách giao diện thiếu thống nhất góp phần gây khó |
| --- | --- |
| **Shotgun Surgery** | Một thay đổi tên field, status hay lỗi phải sửa nhiều caller/adapter |
| **Duplicate Code** | Mỗi controller lặp xử lý `null`, 404, mapping lỗi và status |
| **Long Method** | Một use case chứa nhiều nhánh cho từng backend và các convention riêng |
| **Large Class** | Một “manager” chứa mọi overload, flag và mapping của mọi hệ thống |
| **Feature Envy** | Caller hiểu sâu cấu trúc payload hoặc status nội bộ của adapter |
| **Inappropriate Intimacy** | Hai lớp phải biết tên field, trạng thái và cách xử lý lỗi của nhau |
| **Middle Man** | Thêm nhiều wrapper chỉ đổi tên method mà không mang giá trị hợp đồng |
| **Premature Generalization** | Tạo universal interface trước khi biết các operation có tương đương không |
| **Repeated Conditionals** | Caller lặp phân nhánh theo loại backend để sửa khác biệt hợp đồng |
| **Data Clumps / Long Parameter List** | Các ID, tenant, time range và option đi cùng nhau nhưng thứ tự không nhất quán |

**Một interface tốt không chỉ làm code ngắn hơn.** Nó chuyển các khác biệt kỹ thuật về đúng adapter và giữ phần nghiệp vụ có thể hiểu theo một hợp đồng rõ ràng.

## 26. Quy trình review bốn chiều theo bằng chứng

```mermaid
flowchart TD
    A["Phát hiện các API có vẻ cùng năng lực"] --> B["Ghi use case và consumer thực"]
    B --> C["So tên, tham số, kết quả, hợp đồng hành vi"]
    C --> D{"Có thực sự cùng nghĩa và cùng trách nhiệm?"}
    D -- "Không" --> E["Giữ tách biệt; đặt tên rõ sự khác nhau"]
    D -- "Chưa rõ" --> F["Tìm caller, lịch sử, contract, owner, runtime"]
    F --> C
    D -- "Có" --> G["Chốt contract chung có thể thay thế"]
    G --> H["Tạo adapter hoặc parameter/result type"]
    H --> I["Thêm contract tests và characterization tests"]
    I --> J["Chuyển caller có kiểm soát, giữ tương thích"]
    J --> K["Đánh giá API, lỗi, quyền và chi phí bảo trì"]
```

Các bước cụ thể:

1. **Ghi tên năng lực:** “tra cứu ghi danh trong tenant”, không phải “chuẩn hóa mọi method repository”.
2. **Lập danh sách implementation và caller:** tìm các port, adapter, endpoint, job và client ngoài repository.
3. **Đối chiếu tên gọi:** cùng động từ có cùng nghĩa? Khác động từ có cùng trách nhiệm?
4. **Đối chiếu tham số:** nguồn tenant, định dạng ID, đơn vị thời gian, default, optional, pagination.
5. **Đối chiếu kết quả:** domain object, DTO, `null`, `undefined`, exception, Result, HTTP status.
6. **Đối chiếu hành vi:** authorization, tác dụng phụ, freshness, retry, timeout, idempotency, thứ tự và version.
7. **Chốt những điều có thể thống nhất:** contract chung cho cùng năng lực; giữ khác biệt nghiệp vụ thực.
8. **Chọn kỹ thuật nhỏ nhất:** rename có lộ trình, parameter object, adapter, mapper hoặc tách query/command.
9. **Khóa hành vi và tương thích:** characterization test, contract test dùng chung, integration test ở các nguồn thật.
10. **Chuyển đổi và đo lại:** caller có bớt nhánh backend-specific không? Lỗi có rõ hơn không? Có tạo abstraction giả hoặc shim tồn đọng không?

### Mẫu ghi nhận một quyết định

```text
Năng lực: [...]
Các provider: [...]
Consumer: [...]

Tên gọi:
  A: [...]
  B: [...]
Tham số:
  bắt buộc / optional / đơn vị / default / tenant [...]
Kết quả:
  kiểu / không tìm thấy / lỗi / nullability [...]
Hợp đồng hành vi:
  authorization / side effect / freshness / retries / version [...]

Có cùng năng lực để thay thế không?
  [Có / Không / Chưa đủ bằng chứng]

Giải pháp:
  [giữ riêng / đổi tên / adapter / parameter object /
   result type / hợp đồng chung]

Rủi ro tương thích:
  [public API, SDK, schema, persistence, client ngoài repo]

Kiểm thử:
  [characterization, shared contract, integration, security]

Chưa xác minh:
  [...]
```

## 27. Bài tập thực hành: hai cổng cấp chứng nhận

Một hệ thống cấp chứng nhận khóa học có hai API:

```ts
type Certificate = Readonly<{
  certificateId: string;
  enrollmentId: string;
  issuedAtUtcMs: number;
}>;

interface CertificateGatewayA {
  issue(
    enrollmentId: string,
    studentId: string
  ): Promise<Certificate>;
}

interface CertificateGatewayB {
  generate(input: {
    learnerId: string;
    enrollmentId: string;
    allowDuplicate?: boolean;
  }): Promise<{
    id: string;
    timeSeconds: number;
    alreadyIssued: boolean;
  }>;
}
```

Thông tin bổ sung giả định:

- Cả hai gateway đều cấp chứng nhận sau khi một ghi danh đã hoàn thành đủ điều kiện.
- Gateway A trả kết quả hiện có nếu gọi lặp với cùng ghi danh.
- Gateway B với `allowDuplicate = true` có thể tạo chứng nhận mới cho một ghi danh đã cấp.
- Gateway B trả thời gian bằng **giây**, trong khi Certificate dùng **mili giây**.
- Gateway A ném lỗi `ENROLLMENT_NOT_ELIGIBLE` khi chưa đủ điều kiện.
- Gateway B hiện trả lỗi chung `GENERATION_FAILED` cho nhiều nguyên nhân.

### Câu hỏi

1. Hai API có thực sự cung cấp **cùng một năng lực** ở tất cả trường hợp không? Điều gì cần xác minh?
2. Đối chiếu **tên gọi**: `issue` và `generate` hứa điều gì? Có nên dùng chung `issueForEnrollment`?
3. Đối chiếu **tham số**: `studentId` và `learnerId` có cùng nghĩa không? `allowDuplicate` thay đổi hợp đồng như thế nào?
4. Đối chiếu **kết quả**: `issuedAtUtcMs` so với `timeSeconds` cần chuyển đổi ra sao, có rủi ro làm tròn/tràn số không?
5. Đối chiếu **lỗi**: có được chuyển tất cả `GENERATION_FAILED` thành `ENROLLMENT_NOT_ELIGIBLE` không? Vì sao?
6. Hãy thiết kế `CertificateIssuer` nếu sản phẩm xác nhận một hợp đồng chung **không tạo chứng nhận trùng**.
7. Nếu sản phẩm cần năng lực “cấp lại bản mới” có thẩm quyền riêng, nên đặt nó thành option của `issue` hay operation riêng? Giải thích.
8. Đề xuất ít nhất **sáu contract test** cho các implementation thực sự tương đương.
9. Nêu điều kiện có thể cần **idempotency key**, transaction, audit và retry.
10. Nếu API A đã là public SDK, cần quy trình gì trước khi đổi signature?
11. Chỉ ra một trường hợp **giữ hai interface khác nhau** là lựa chọn đúng.
12. Viết quyết định ngắn có bằng chứng, rủi ro và kiểm thử thay vì chỉ nói “hai method không giống nhau”.

### Gợi ý đối chiếu

- `issue` và `generate` có thể là cùng năng lực **chỉ khi** hợp đồng về cấp một lần/cấp lại, điều kiện hợp lệ và lỗi được thống nhất.
- `allowDuplicate` không chỉ là khác biệt cú pháp: nó có thể **thay đổi tác dụng phụ và idempotency**. Không ép nó thành `false` mặc định mà chưa kiểm các caller đang dùng.
- `studentId` và `learnerId` cần được xác nhận cùng nghĩa; không tự đổi tên nếu một hệ thống gọi “student” là người được cấp còn hệ thống khác gọi “learner” là tài khoản hiện tại.
- Quy đổi `timeSeconds * 1000` phải kiểm kiểu, độ chính xác số và nguồn thời gian; không chỉ đổi tên field.
- Không gộp mọi lỗi vào một mã “không đủ điều kiện”, vì lỗi hạ tầng hoặc dữ liệu không hợp lệ cần đường xử lý khác.
- Contract test nên gồm: đủ điều kiện, không đủ điều kiện, gọi lặp, hai lời gọi cạnh tranh, kết quả đúng ghi danh/người học, thời điểm đúng đơn vị, lỗi và side effect được công bố rõ.
- Có thể có một operation `issueForEnrollment` idempotent và một operation **`reissueCertificate` riêng** nếu thực sự có quyền/nghiệp vụ cấp lại.
- Nếu hai gateway khác nhau về khả năng có chủ đích, không nên dùng một interface ép implementation thiếu năng lực; cân nhắc các port riêng hoặc adapter theo capability.

## 28. Ghi nhớ

**Inconsistent Interfaces không phải đơn thuần là vấn đề đặt tên.** Nó là rủi ro khi những thành phần dự kiến thay thế nhau lại khác **từ vựng, tham số, cấu trúc kết quả hoặc hợp đồng hành vi**, khiến caller phải nhớ và xử lý những ngoại lệ không thuộc trách nhiệm của mình.

Khi thấy hai API có vẻ giống nhau, hãy hỏi:

1. **Chúng có hứa cùng một năng lực cho cùng loại consumer không?**
2. **Tên method, thứ tự/ý nghĩa tham số và đơn vị dữ liệu có rõ, nhất quán không?**
3. **Khi thành công, không tìm thấy, bị từ chối hoặc hạ tầng lỗi, kết quả có đúng cùng nghĩa không?**
4. **Side effect, idempotency, quyền, freshness và phiên bản có tương thích không?**
5. **Chuẩn hóa có thật sự giảm việc sửa caller và tăng khả năng kiểm chứng, hay chỉ tạo thêm một lớp chuyển tiếp?**

Đích đến không phải **mọi interface trông giống nhau**. Đích đến là **những năng lực tương đương có hợp đồng rõ, những năng lực khác biệt được đặt tên đúng, và những khác biệt kỹ thuật được giữ ở đúng ranh giới**. Chỉ refactor khi có bằng chứng rằng thay đổi cải thiện tính đúng đắn, khả năng thay thế và khả năng bảo trì.
