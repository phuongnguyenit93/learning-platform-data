# Giữ tính tương thích của API công khai và bên sử dụng ngoài kho mã

Một nhóm đổi tên trường JSON từ customerId thành customer_id để thống nhất quy ước. Tất cả unit test và ứng dụng trong monorepo đều đã cập nhật, CI xanh. Sau khi phát hành, một đối tác tích hợp bên ngoài bắt đầu nhận lỗi vì client của họ vẫn đọc customerId. Nhóm không tìm thấy caller đó trong repository, nên không biết có bao nhiêu hệ thống bị ảnh hưởng.

Đây là rủi ro thường gặp khi thay đổi **API công khai**: consumer có thể nằm ngoài kho mã, ngoài tổ chức hoặc trong một phiên bản ứng dụng cũ chưa thể cập nhật ngay. Một thay đổi nhỏ về tên field, kiểu dữ liệu, trạng thái, mặc định, thứ tự xử lý hay thời điểm phát event có thể phá vỡ hợp đồng mà consumer đang dựa vào.

Bài học thuộc chương **Rủi ro và đánh đổi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Khi refactor một boundary công khai, mục tiêu thiết kế tốt phải đi cùng khả năng chuyển đổi an toàn của những consumer hiện hữu.

Trọng tâm của bài:

> **Một API công khai là hợp đồng với những consumer mà nhóm có thể không nhìn thấy. Trước khi đổi hợp đồng, hãy xác định phần nào có thể quan sát, ai có thể đang phụ thuộc vào nó, thay đổi có tương thích ở cả kiểu dữ liệu lẫn hành vi hay không, và consumer sẽ có đường chuyển đổi nào.**

Ta sẽ phân biệt các dạng compatibility, nhận diện breaking change không hiển nhiên, thiết kế deprecation và migration, dùng chiến lược expand–migrate–contract, rồi bảo vệ hợp đồng bằng schema, contract tests, tài liệu và kế hoạch phát hành.

## 1. API công khai là hợp đồng có consumer bên ngoài

API không chỉ là HTTP endpoint. Một boundary có thể được xem là công khai khi một consumer độc lập có thể dựa vào nó để tích hợp hoặc trao đổi dữ liệu.

Ví dụ:

- REST/GraphQL API;
- SDK/package được phát hành;
- CLI và command-line flags;
- Webhook và event/message schema;
- File import/export hoặc định dạng báo cáo;
- Plugin interface;
- Extension point;
- Public database view hoặc stored procedure mà đối tác được phép truy cập;
- Configuration format được triển khai ở môi trường của khách hàng.

Điểm chung: **producer không kiểm soát đồng thời mọi consumer và thời điểm họ nâng cấp**.

### 1.1. Public không đồng nghĩa với internet-facing

Một API chỉ được dùng bởi đối tác qua VPN vẫn có thể là API công khai đối với nhóm sở hữu nó. Một package nội bộ được nhiều repository độc lập sử dụng cũng có thể có compatibility obligation. Ngược lại, một private method trong cùng module thường không cần chính sách versioning như public endpoint.

Hãy xác định boundary dựa trên **quyền sở hữu và khả năng cập nhật consumer**, không chỉ dựa vào URL có public hay không.

### 1.2. Consumer ngoài repository khó quan sát

Trong monorepo, có thể tìm caller bằng code search. Với consumer bên ngoài, producer có thể chỉ biết:

- API key/client ID đã đăng ký;
- Request count theo endpoint/version;
- SDK version được gửi trong User-Agent nếu client cung cấp;
- Webhook subscription;
- Support ticket hoặc integration owner;
- Contract test do đối tác chia sẻ;
- Thời điểm request cuối cùng.

Những tín hiệu này không chứng minh đã tìm thấy tất cả consumer. Có client không gửi version, có consumer chỉ hoạt động theo mùa hoặc chạy trong hệ thống ít được quan sát.

### 1.3. Compatibility là lời hứa theo thời gian

Khi phát hành một API, nhóm đang hứa rằng consumer có thể tiếp tục dùng các khả năng và semantics đã công bố trong một khoảng thời gian hoặc phiên bản hỗ trợ nhất định.

Lời hứa đó cần làm rõ:

- Hợp đồng nào được bảo vệ;
- Phiên bản nào còn được hỗ trợ;
- Thay đổi nào được xem là breaking;
- Cách thông báo và deprecate;
- Thời gian chuyển đổi;
- Điều kiện ngừng hỗ trợ;
- Cách rollback nếu migration gây lỗi.

Không có chính sách rõ, mỗi lần refactor public boundary có thể trở thành một quyết định tùy hứng.

## 2. Các dạng tương thích cần phân biệt

Một thay đổi có thể tương thích ở một khía cạnh nhưng phá vỡ khía cạnh khác. Không nên chỉ hỏi "code có compile không?".

| Dạng compatibility | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Source compatibility** | Consumer có cần sửa source để build lại không? | Đổi tên method trong SDK |
| **Binary compatibility** | Binary đã build có tiếp tục liên kết/chạy được không? | Xóa symbol hoặc đổi ABI trong thư viện native |
| **Wire/protocol compatibility** | Request/response/message cũ có còn được hiểu không? | Đổi JSON field hoặc HTTP status |
| **Behavioral compatibility** | Cùng request có còn tạo hành vi mà consumer dựa vào không? | Đổi mặc định sort hoặc thời điểm tính phí |
| **Data compatibility** | Dữ liệu cũ và mới có thể đọc/chuyển đổi an toàn không? | Đổi format timestamp trong file export |
| **Operational compatibility** | Giới hạn vận hành có còn phù hợp không? | Giảm rate limit hoặc timeout |
| **Security compatibility** | Quyền truy cập và cách xác thực có thay đổi không? | Bắt buộc thêm scope mới |

Một thay đổi có thể giữ nguyên JSON schema nhưng đổi nghĩa status "paid" từ "đã authorize" thành "đã capture". Đó là **breaking change về behavior** dù kiểu dữ liệu không đổi.

### 2.1. Source compatibility

Với SDK TypeScript:

~~~ts
// API cũ
client.getCustomer(customerId);
~~~

Nếu đổi method thành:

~~~ts
client.fetchCustomer(customerId);
~~~

consumer phải sửa source. Đây là breaking change đối với source-level API, kể cả HTTP endpoint phía dưới vẫn giữ nguyên.

### 2.2. Wire compatibility

Một consumer gửi:

~~~json
{
  "customerId": "cus-42"
}
~~~

Nếu server chỉ nhận customer_id, request cũ không còn được chấp nhận. Đây là breaking change trên wire contract.

### 2.3. Behavioral compatibility

Giả sử endpoint vẫn trả:

~~~json
{
  "status": "pending"
}
~~~

Nhưng trước đây pending có nghĩa là "đang chờ authorize"; sau thay đổi nó có nghĩa "đã authorize, chờ capture". Schema không đổi, nhưng consumer có thể gửi email hoặc giao hàng sai thời điểm.

### 2.4. Compatibility không phải chỉ là giữ tên

Giữ nguyên method/field mà đổi:

- Đơn vị tiền;
- Timezone hoặc precision;
- Quy tắc làm tròn;
- Default sort;
- Pagination;
- Retry behavior;
- Error mapping;
- Authorization;
- Idempotency;
- Thời điểm event được phát;

cũng có thể phá vỡ consumer. **Semantics là một phần của API contract.**

## 3. Nhận diện breaking change

Một breaking change là thay đổi khiến một consumer tuân thủ hợp đồng cũ không còn hoạt động đúng mà không cần sửa hoặc cấu hình lại.

### 3.1. Các thay đổi thường là breaking

| Thay đổi | Vì sao có thể phá consumer |
| --- | --- |
| Xóa hoặc đổi tên field/method/endpoint | Consumer cũ không tìm thấy thành phần |
| Đổi kiểu dữ liệu | Parser, compiler hoặc validation thất bại |
| Thêm field bắt buộc trong request | Client cũ không gửi field |
| Thu hẹp enum/giá trị được chấp nhận | Input trước đây hợp lệ bị từ chối |
| Đổi ý nghĩa enum/status | Consumer hiểu sai trạng thái |
| Đổi đơn vị hoặc precision | Consumer tính sai giá trị |
| Đổi default behavior | Request không chỉ định option có kết quả khác |
| Thay đổi thứ tự hoặc semantics pagination | Consumer bỏ sót/trùng dữ liệu |
| Đổi HTTP status/error shape | Client error handler không parse được |
| Tăng auth scope bắt buộc | Token cũ mất quyền |
| Giảm rate limit/timeout | Consumer vượt giới hạn hoặc timeout |
| Đổi event timing/order | Consumer xử lý trước/sau sai kỳ vọng |
| Xóa webhook event hoặc đổi schema | Consumer không parse được message |
| Đổi format export | Pipeline downstream lỗi |

### 3.2. Những thay đổi "chỉ thêm" vẫn có thể breaking

Nhiều người cho rằng thêm field optional luôn an toàn. Điều đó không đúng với mọi consumer:

- JSON decoder strict có thể từ chối field không biết;
- Schema validation có thể dùng additionalProperties: false;
- Consumer dùng exhaustive switch có thể lỗi khi enum mới xuất hiện;
- Schema/type generation có thể buộc cập nhật khi thêm variant;
- Snapshot test có thể thất bại vì response có thêm field;
- Consumer tính chữ ký/hash trên toàn bộ payload có thể nhận kết quả khác.

Ví dụ thêm enum:

~~~ts
type PaymentStatus =
  | "pending"
  | "authorized"
  | "captured";
~~~

Nếu consumer đang exhaustive:

~~~ts
function label(status: PaymentStatus): string {
  switch (status) {
    case "pending": return "Đang chờ";
    case "authorized": return "Đã xác thực";
    case "captured": return "Đã thu tiền";
    default: {
      const exhaustive: never = status;
      return exhaustive;
    }
  }
}
~~~

Thêm "refunded" có thể làm consumer phải sửa code để compile lại. Với public API, enum mở rộng có thể an toàn hơn nếu contract hướng dẫn consumer xử lý unknown value; nhưng điều đó phải được thiết kế ngay từ đầu.

### 3.3. Request và response có rủi ro khác nhau

- Thêm field optional vào **request** thường có thể tương thích nếu server bỏ qua khi thiếu và không hiểu sai giá trị.
- Thêm field vào **response** có thể phá strict decoder hoặc consumer dùng schema đóng.
- Thêm giá trị enum vào request có thể khiến server cũ từ chối.
- Thêm giá trị enum vào response có thể khiến client cũ không xử lý được.

Đừng gắn nhãn "additive = safe" mà không xem consumer contract.

## 4. Ví dụ: đổi API khách hàng

Giả sử API v1 trả:

~~~json
{
  "id": "cus-42",
  "customerId": "cus-42",
  "displayName": "An",
  "status": "active"
}
~~~

Một số consumer dùng id, một số dùng customerId; nhóm muốn chuẩn hóa và chỉ giữ id. Ngoài ra, nhóm muốn đổi status từ chuỗi thành object có thêm metadata.

### 4.1. Thay đổi trực tiếp có rủi ro

~~~json
{
  "id": "cus-42",
  "displayName": "An",
  "status": {
    "value": "active",
    "changedAt": "2030-01-01T00:00:00Z"
  }
}
~~~

Hai thay đổi cùng lúc:

1. Xóa customerId;
2. Đổi kiểu status từ string sang object.

Nếu có consumer bên ngoài, producer không thể biết tất cả caller đã cập nhật. Test nội bộ xanh không chứng minh an toàn.

### 4.2. Thiết kế chuyển tiếp

Có thể giữ response cũ và bổ sung một field mới:

~~~json
{
  "id": "cus-42",
  "customerId": "cus-42",
  "displayName": "An",
  "status": "active",
  "statusDetails": {
    "value": "active",
    "changedAt": "2030-01-01T00:00:00Z"
  }
}
~~~

Trong giai đoạn chuyển tiếp:

- customerId vẫn trả về với semantics cũ;
- id được công bố là field chuẩn mới;
- status giữ kiểu string;
- statusDetails là field bổ sung;
- Tài liệu nêu field nào được khuyến nghị và thời điểm deprecate field cũ.

Sau khi có bằng chứng consumer đã chuyển, nhóm mới xem xét loại bỏ field cũ trong một release/bản API có lộ trình breaking rõ.

### 4.3. Đừng giữ hai field nhưng để chúng khác nhau

Nếu response có cả id và customerId, contract phải nói chúng đại diện cùng một identifier. Nếu một field có thể khác field kia, consumer sẽ không biết field nào có thẩm quyền.

Tốt nhất tạo một nguồn dữ liệu duy nhất và serialize ra hai alias trong giai đoạn chuyển tiếp. Test phải khẳng định hai field đồng nhất.

## 5. Versioning: khi nào cần version mới?

Versioning giúp consumer chọn contract tương thích, nhưng thêm version cũng tạo chi phí duy trì.

### 5.1. Semantic Versioning

Với package/library áp dụng SemVer:

- **PATCH:** sửa lỗi tương thích, không thay đổi public API theo cách phá consumer;
- **MINOR:** thêm chức năng tương thích ngược theo chính sách của package;
- **MAJOR:** thay đổi không tương thích.

SemVer không tự giải quyết compatibility. Cần xác định:

- Public surface nào được tính là API;
- Có bảo đảm behavior không;
- Package trước 1.0 có chính sách khác không;
- Dependency transitive có ảnh hưởng không;
- Có generated types/SDK riêng không.

Một thay đổi có thể là minor theo type signature nhưng breaking về runtime behavior. SemVer chỉ có ích khi nhóm phân loại thay đổi trung thực.

### 5.2. HTTP API versioning

Các cách phổ biến:

| Cách | Ví dụ | Đặc điểm |
| --- | --- | --- |
| URI version | /v1/customers, /v2/customers | Dễ quan sát và routing |
| Header version | Accept: application/vnd.example.v2+json | URL ổn định, client phải gửi header |
| Media type/schema version | Content negotiation | Hợp với representation khác nhau |
| Query version | ?api-version=2 | Dễ dùng nhưng cần quản lý caching và URL |

Chọn một cơ chế nhất quán. Đừng tạo version mới chỉ vì implementation được refactor nội bộ; version phản ánh thay đổi hợp đồng mà consumer quan sát được.

### 5.3. Versioning event

Event có thể sống lâu trong queue, log hoặc data lake. Một consumer mới có thể đọc event được phát từ nhiều tháng trước. Cần xác định:

- Event type và schema version;
- Consumer có bỏ qua field lạ được không;
- Field nào bắt buộc;
- Có giữ payload cũ để replay không;
- Có migration hoặc upcaster không;
- Event ordering và idempotency semantics.

Đổi tên field trong event có thể ảnh hưởng consumer chưa chạy thường xuyên, ngay cả khi API HTTP đã chuyển đổi xong.

### 5.4. Tránh duy trì quá nhiều major version

Mỗi major version có thể cần:

- Routing và deployment;
- Schema/model riêng;
- Test riêng;
- Documentation;
- Security patch;
- Support và telemetry;
- Migration guide;
- Monitoring và deprecation process.

Nếu v1 và v2 cùng chạy lâu, producer phải xử lý hai hợp đồng. Hãy ưu tiên thay đổi tương thích khi có thể và chỉ tạo major version khi thay đổi thật sự cần.

## 6. Deprecation: thông báo trước khi loại bỏ

**Deprecation** nghĩa là một API/field/behavior vẫn còn hoạt động nhưng không được khuyến nghị dùng cho tích hợp mới và có kế hoạch ngừng hỗ trợ. Deprecation không đồng nghĩa xóa ngay.

Một thông báo deprecation hữu ích phải nói:

- Thành phần nào bị deprecate;
- Vì sao;
- Thay thế bằng gì;
- Có khác biệt semantics nào;
- Phiên bản/thời điểm nào bắt đầu;
- Thời hạn hỗ trợ;
- Link tới migration guide;
- Kênh hỗ trợ hoặc người sở hữu.

### 6.1. Ví dụ tài liệu deprecation

~~~text
Deprecated: response field customerId

Replacement: id

Meaning: both fields identify the same customer resource.

Compatibility: customerId remains available during the
v1 migration window. New integrations should use id.

Removal: only in a separately announced breaking release.

Migration: read id; if supporting older deployments,
fall back to customerId when id is absent.
~~~

Thông báo phải nhất quán với thực tế. Không công bố ngày xóa nếu nhóm chưa có kế hoạch và năng lực hỗ trợ.

### 6.2. HTTP deprecation headers

Một số API dùng các response headers như Deprecation, Sunset hoặc Link để thông báo trạng thái và tài liệu. Chúng hữu ích khi consumer/monitoring đọc header, nhưng **không thay thế changelog, email thông báo, migration guide hoặc trao đổi với owner**.

Ví dụ minh họa:

~~~http
Deprecation: @2030-06-01T00:00:00Z
Sunset: Tue, 01 Dec 2030 00:00:00 GMT
Link: <https://api.example.test/docs/migrations/customer-id>; rel="deprecation"
~~~

Định dạng và cách triển khai cần tuân theo chuẩn/API gateway của hệ thống. Đừng phát header với ngày giả hoặc một URL không tồn tại.

### 6.3. Deprecation không thể chỉ dựa vào request count

Một consumer có thể chỉ gọi API mỗi quý hoặc chỉ chạy trong mùa cao điểm. Không thấy traffic trong 30 ngày không chứng minh API không còn được dùng.

Hãy kết hợp:

- Registry/API key;
- Integration owner;
- Consumer version;
- Support/partner confirmation;
- Lịch vận hành đã biết;
- Request telemetry theo khoảng thời gian đủ dài;
- Thông báo nhiều kênh.

Nếu không thể xác định tất cả consumer, cần chính sách an toàn hơn hoặc thời gian hỗ trợ dài hơn.

## 7. Chiến lược Expand–Migrate–Contract

Một cách chuyển đổi public contract an toàn là chia thành ba giai đoạn:

1. **Expand:** thêm khả năng mới trong khi contract cũ vẫn hoạt động;
2. **Migrate:** chuyển consumer sang contract mới;
3. **Contract:** loại bỏ contract cũ sau khi có đủ bằng chứng và đúng chính sách.

### 7.1. Sơ đồ chuyển đổi

~~~mermaid
flowchart TD
    A["Contract v1 đang hoạt động"] --> B["EXPAND: thêm field/API mới"]
    B --> C["Giữ v1 và v2/new alias cùng hoạt động"]
    C --> D["MIGRATE: cập nhật consumer theo từng nhóm"]
    D --> E["Theo dõi traffic, lỗi và xác nhận owner"]
    E --> F{"Consumer cũ đã chuyển và thời hạn đủ?"}
    F -- "Chưa" --> D
    F -- "Đủ bằng chứng" --> G["CONTRACT: deprecate rồi loại bỏ theo policy"]
    G --> H["Chỉ giữ contract mới được hỗ trợ"]
~~~

### 7.2. Expand

Ví dụ:

- Thêm id nhưng giữ customerId;
- Thêm endpoint mới nhưng giữ endpoint cũ;
- Thêm event schema v2 và tiếp tục phát/đọc v1 theo kế hoạch;
- Thêm optional request field với default tương thích;
- Cho SDK mới hỗ trợ method mới trong khi method cũ còn hoạt động.

Đừng thay đổi semantics của field cũ trong giai đoạn expand. Hai field phải có mapping rõ.

### 7.3. Migrate

Chuyển consumer theo thứ tự có thể kiểm soát:

- Consumer nội bộ;
- SDK chính thức;
- Partner có integration owner;
- Consumer ít traffic hoặc chạy theo lịch;
- Consumer không rõ owner.

Có thể cung cấp adapter hoặc compatibility layer. Nhưng adapter phải có thời hạn và owner, tránh trở thành legacy code vĩnh viễn.

### 7.4. Contract

Chỉ loại bỏ phần cũ khi:

- Đã hết thời hạn hỗ trợ công bố;
- Consumer quan trọng đã chuyển hoặc có quyết định xử lý rõ;
- Telemetry không còn thấy traffic cũ trong khoảng thời gian phù hợp;
- Không còn event cũ cần replay hoặc payload lưu trữ cần đọc;
- Có migration/rollback plan;
- Security/legal/contractual obligation cho phép.

Nếu không đủ bằng chứng, tiếp tục hỗ trợ hoặc tạo một quyết định rủi ro có người chịu trách nhiệm. Không âm thầm xóa API.

## 8. Consumer-driven contract tests

Unit tests trong producer chỉ xác minh implementation theo giả định của producer. Chúng không chứng minh mọi consumer hiểu payload giống nhau.

**Consumer-driven contract test (CDC)** mô tả những phần của provider contract mà consumer thực sự dùng, rồi xác minh provider vẫn đáp ứng các kỳ vọng đó.

### 8.1. Ví dụ consumer contract

Consumer A chỉ cần:

- id là string;
- displayName là string;
- status là một giá trị trong tập mà consumer xử lý;
- Response có status code phù hợp.

Consumer B còn cần:

- customerId alias;
- status string;
- createdAt ở định dạng ISO 8601.

Hai consumer có thể có contract khác nhau. Provider cần biết những phần nào là dependency thật.

### 8.2. Contract test không phải snapshot toàn bộ response

Một snapshot lớn có thể fail khi thêm field không liên quan. Consumer-driven contract nên tập trung vào:

- Field được consumer đọc;
- Kiểu dữ liệu và constraint;
- Error/status behavior;
- Semantics cần thiết;
- Headers/auth nếu ảnh hưởng;
- Các side effect hoặc timing mà consumer dựa vào.

Đừng bỏ qua field mới nếu consumer strict parser yêu cầu schema đóng; điều đó cần được mô hình hóa thành contract rõ.

### 8.3. Ví dụ test provider response

~~~ts
// customer-api.contract.test.ts
import { describe, expect, it } from "vitest";

type CustomerResponse = {
  id: string;
  customerId: string;
  displayName: string;
  status: "active" | "suspended";
};

async function getCustomerResponse(
  customerId: string
): Promise<CustomerResponse> {
  // Trong dự án thật, gọi handler/provider test fixture.
  return {
    id: customerId,
    customerId,
    displayName: "An",
    status: "active",
  };
}

describe("consumer contract: customer summary", () => {
  it("giữ alias cũ và field chuẩn mới đồng nhất", async () => {
    const response = await getCustomerResponse("cus-42");

    expect(typeof response.id).toBe("string");
    expect(response.customerId).toBe(response.id);
    expect(typeof response.displayName).toBe("string");
    expect(["active", "suspended"]).toContain(response.status);
  });
});
~~~

Đây là **test minh họa** trên một response fixture, chưa phải CDC đầy đủ và chưa chạy với provider thật. Trong hệ thống thực, test phải gọi provider handler hoặc kiểm tra artifact/schema được phát hành; nếu chỉ test object literal tự tạo, nó không bảo vệ serialization hoặc routing.

### 8.4. Provider verification

Provider verification xác minh implementation của provider đáp ứng các contract đã được consumer công bố. Với nhiều consumer:

- Lưu contract theo consumer/version;
- Chạy verification trong CI hoặc pipeline phát hành;
- Báo contract nào fail;
- Quản lý contract cũ/consumer đã nghỉ;
- Tránh để consumer contract không được cập nhật trở thành rào cản vô hạn.

CDC giúp giảm bất ngờ, nhưng không thể tự khám phá consumer chưa đăng ký.

## 9. Schema evolution cho JSON và event

### 9.1. Thêm field optional

Một response có thể thêm:

~~~json
{
  "id": "cus-42",
  "displayName": "An",
  "locale": "vi-VN"
}
~~~

Điều kiện tương thích phụ thuộc consumer:

- Consumer bỏ qua unknown fields;
- Schema không cấm field bổ sung;
- Không thay default/semantics của field cũ;
- Không đưa dữ liệu nhạy cảm ngoài contract;
- SDK/type generation không làm consumer lỗi.

### 9.2. Thêm field required trong request

Nếu server bắt đầu yêu cầu:

~~~json
{
  "customerId": "cus-42",
  "region": "VN"
}
~~~

client cũ chỉ gửi customerId sẽ bị từ chối. Có thể expand bằng cách server cho phép thiếu field với default tương thích, thu thập consumer usage, sau đó mới chuyển thành required trong major version nếu thực sự cần.

### 9.3. Enum và unknown values

Với response enum, consumer nên cân nhắc:

~~~ts
type KnownStatus =
  | "pending"
  | "authorized"
  | "captured";

function displayStatus(value: string): string {
  switch (value as KnownStatus) {
    case "pending": return "Đang chờ";
    case "authorized": return "Đã xác thực";
    case "captured": return "Đã thu tiền";
    default: return "Trạng thái chưa được hỗ trợ";
  }
}
~~~

Trong code production, cần validate/parse unknown value thay vì ép kiểu không kiểm chứng. Một kiểu string hoặc wrapper Known | Unknown có thể phù hợp hơn closed union nếu server có quyền mở rộng trạng thái mà không nâng version.

### 9.4. Event phải hỗ trợ replay

Event có thể được đọc sau khi producer đã triển khai nhiều phiên bản. Cần:

- Event ID ổn định;
- Event type và schema version;
- Timestamp/correlation ID;
- Semantics của event;
- Consumer idempotency;
- Chính sách unknown fields/enum;
- Upcaster hoặc adapter nếu cần đọc payload cũ.

Không đổi nghĩa một event type đã phát. Nếu ý nghĩa thay đổi, tạo event type/version mới và migration rõ.

## 10. Compatibility của SDK và package

Public SDK có cả API source và behavior runtime.

### 10.1. Đổi tên method an toàn hơn bằng alias

~~~ts
export class CustomerClient {
  async fetchCustomer(id: string): Promise<Customer> {
    return this.transport.get("/customers/" + id);
  }

  /** @deprecated Use fetchCustomer. */
  async getCustomer(id: string): Promise<Customer> {
    return this.fetchCustomer(id);
  }
}
~~~

Alias giữ source compatibility trong giai đoạn chuyển tiếp. Tài liệu và release note phải chỉ rõ method cũ được deprecate, method mới thay thế và phiên bản dự kiến loại bỏ. Không tạo vòng gọi qua lại giữa hai method.

### 10.2. Thay đổi type

Đổi:

~~~ts
type CreateCustomerInput = {
  name: string;
};
~~~

thành:

~~~ts
type CreateCustomerInput = {
  name: string;
  region: string;
};
~~~

có thể breaking vì consumer cũ không truyền region. Nếu có default tương thích, có thể thêm optional trước:

~~~ts
type CreateCustomerInput = {
  name: string;
  region?: string;
};
~~~

Sau khi có migration window, mới cân nhắc yêu cầu field trong major release. Nếu default không thể suy ra an toàn, cần hỏi consumer hoặc cung cấp endpoint/version mới.

### 10.3. Export surface

Một package có thể vô tình biến helper thành public API nếu export từ root:

~~~ts
export { CustomerClient } from "./customer-client";
export { normalizeInternalStatus } from "./internal/normalize-status";
~~~

Nếu consumer bắt đầu import helper, nhóm có thể phải duy trì nó lâu dài. Hãy quản lý public export surface có chủ đích và đánh dấu internal API.

### 10.4. Runtime behavior của SDK

Một method giữ signature nhưng đổi:

- Retry mặc định;
- Timeout;
- Header mặc định;
- Cách serialize undefined/null;
- Throw/reject behavior;
- Logging/redaction;
- Cách refresh token;

cũng có thể phá consumer. Test compatibility cần kiểm tra behavior runtime, không chỉ type declarations.

## 11. Compatibility của database và file format

Public contract có thể không phải HTTP. Một số hệ thống cung cấp file CSV, JSONL, database view hoặc schema được consumer tải xuống.

### 11.1. File export

Thay header CSV customer_id thành id có thể phá pipeline downstream. Có thể thêm cột mới trước, giữ cột cũ trong thời gian chuyển tiếp, công bố schema/version và ngừng cột cũ theo lịch.

Đừng thay thứ tự cột nếu consumer đọc theo vị trí thay vì tên. Một thay đổi tưởng chỉ là formatting cũng có thể là wire break.

### 11.2. Database schema expand–contract

Một migration an toàn thường:

1. Thêm cột mới nullable hoặc có default tương thích;
2. Deploy code có thể đọc/ghi cả schema cũ và mới;
3. Backfill dữ liệu;
4. Chuyển consumer sang cột mới;
5. Theo dõi dữ liệu/traffic;
6. Ngừng ghi cột cũ;
7. Chỉ xóa cột cũ khi không còn consumer phụ thuộc.

Nếu external consumer truy cập database view, stored procedure hoặc replica, schema migration cần xem cả những consumer đó. Không chỉ kiểm tra ORM trong repository.

### 11.3. File format cần version

Một export có thể chứa:

~~~json
{
  "schemaVersion": 1,
  "generatedAt": "2030-01-01T00:00:00Z",
  "customers": []
}
~~~

Version giúp importer chọn parser phù hợp. Nhưng version không thay thế schema documentation, backward reader và test fixture của dữ liệu cũ.

## 12. Kế hoạch migration cho consumer ngoài kho mã

Consumer bên ngoài không thể được cập nhật bằng một commit chung. Cần quy trình chuyển đổi có owner và quan sát.

### 12.1. Lập danh sách consumer

Thu thập từ:

- API key/client registration;
- Partner integration registry;
- SDK download/version telemetry nếu có;
- Webhook subscriptions;
- Request logs theo client;
- Support ticket và account owner;
- Tài liệu triển khai;
- Consumer chạy theo batch/seasonal schedule.

Ghi rõ mức độ tin cậy. "Không thấy traffic" khác với "đã xác nhận consumer ngừng dùng".

### 12.2. Phân loại mức độ rủi ro

| Nhóm consumer | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Nội bộ, cùng release train | Có thể phối hợp cập nhật | Migrate đồng bộ nếu pipeline cho phép |
| Đối tác có owner rõ | Có thể thông báo và hỗ trợ | Pilot, deadline và xác nhận |
| SDK được phân phối rộng | Nhiều phiên bản đang chạy | Giữ alias/compatibility layer, release major khi cần |
| Consumer ít traffic | Dễ bỏ sót | Theo dõi dài hơn, liên hệ owner |
| Consumer không xác định | Không thể xác minh đã chuyển | Giữ compatibility lâu hơn hoặc có kế hoạch sunset rủi ro rõ |
| Event consumer bất đồng bộ | Có thể đọc message cũ lâu dài | Giữ schema reader/upcaster và kiểm tra replay |

### 12.3. Migration guide cần hành động cụ thể

Một migration guide tốt có:

- Before/after code;
- Request/response mẫu;
- Field/method cũ và thay thế;
- Thay đổi behavior;
- Error mapping;
- Thời gian hỗ trợ;
- Cách test tích hợp;
- Cách rollback hoặc dùng compatibility mode;
- Kênh báo lỗi.

Tránh chỉ viết "hãy chuyển sang v2". Consumer cần biết chính xác phải sửa gì và cách xác minh.

### 12.4. Pilot trước khi mở rộng

Với thay đổi có rủi ro, chọn một consumer có owner và test environment:

1. Chạy contract test;
2. Triển khai canary;
3. Theo dõi lỗi và semantics;
4. Xác nhận dữ liệu/kết quả;
5. Mở rộng sang consumer khác.

Pilot không chứng minh tất cả consumer an toàn, nhưng giúp phát hiện lỗi migration trước khi ảnh hưởng diện rộng.

## 13. Rollout, rollback và compatibility window

### 13.1. Rollout theo khả năng quan sát

Có thể dùng:

- Feature flag cho behavior mới;
- Dual-read hoặc dual-write trong giai đoạn chuyển tiếp;
- Canary theo client/tenant;
- Shadow traffic nếu không gây side effect;
- Version routing;
- Dashboard theo client/version/error;
- Kill switch hoặc fallback.

Không dùng shadow traffic cho command gây side effect như capture payment nếu không có sandbox/idempotency phù hợp.

### 13.2. Rollback cần được thiết kế trước

Một migration có thể deploy code mới rồi backfill dữ liệu. Rollback code không tự đảo ngược dữ liệu đã đổi. Hãy xác định:

- Code cũ có đọc schema mới được không?
- Dual-write có thể tạo divergence không?
- Có backup/snapshot không?
- Có migration ngược an toàn không?
- Consumer đã gửi request theo schema mới chưa?
- Event mới đã được phát và consumer xử lý chưa?

Đôi khi rollback an toàn là **roll forward bằng adapter** thay vì hạ phiên bản ngay.

### 13.3. Compatibility window

Thời gian hỗ trợ cần dựa vào:

- SLA/contract với đối tác;
- Chu kỳ release của consumer;
- Tần suất sử dụng API;
- Mức độ quan trọng của dữ liệu;
- Khả năng quan sát traffic;
- Chi phí duy trì nhiều version;
- Nghĩa vụ bảo mật/pháp lý.

Không có một số ngày đúng cho mọi API. Hãy công bố thời hạn đủ để consumer lên kế hoạch và giữ buffer cho consumer chạy theo lịch.

## 14. Security và privacy cũng là compatibility

Thay đổi bảo mật đôi khi buộc phải phá tương thích, nhưng cần quản lý rủi ro có chủ đích.

Ví dụ:

- Thu hồi auth scheme yếu;
- Bắt buộc scope/permission mới;
- Giảm thời gian sống token;
- Xóa field nhạy cảm khỏi response;
- Thay cách ký webhook;
- Bắt buộc TLS version mới;
- Giới hạn IP hoặc tenant.

Không nên giữ một behavior không an toàn chỉ vì compatibility. Nhưng cần:

- Đánh giá threat và dữ liệu bị ảnh hưởng;
- Xác định consumer nào bị tác động;
- Cung cấp cơ chế chuyển đổi an toàn;
- Thông báo và hỗ trợ theo mức độ có thể;
- Ghi nhận lý do phải thay đổi khẩn cấp;
- Test cả quyền mới và quyền bị từ chối.

Nếu field cũ lộ dữ liệu nhạy cảm, việc giữ alias có thể không phù hợp. Khi đó ưu tiên bảo vệ dữ liệu, giảm exposure và có incident/communication plan thích hợp.

## 15. Những anti-pattern khi giữ compatibility

### 15.1. Giữ alias không có thời hạn

Field/method cũ tồn tại mãi, không ai biết consumer còn dùng hay không. API surface phình ra và mỗi thay đổi phải hỗ trợ nhiều cách gọi.

**Cách xử lý:** gắn owner, deprecation date, usage telemetry và điều kiện removal. Nếu không thể biết consumer, quyết định hỗ trợ dài hạn phải được ghi rõ.

### 15.2. Dual-write nhưng không kiểm tra nhất quán

Producer ghi id và customerId qua hai đường riêng, khiến chúng có thể khác nhau.

**Cách xử lý:** tạo một nguồn dữ liệu chuẩn, serialize alias từ cùng value; test invariant và theo dõi mismatch.

### 15.3. Tạo v2 cho mọi thay đổi

Một field optional mới cũng tạo /v2, nhân đôi routing, docs và support.

**Cách xử lý:** ưu tiên additive compatible changes nếu consumer contract cho phép. Tạo major version khi semantics hoặc shape cần breaking thực sự.

### 15.4. Thay behavior nhưng giữ schema

status "paid" đổi nghĩa từ authorized sang captured nhưng schema không đổi.

**Cách xử lý:** coi semantics là contract; tạo status/event mới hoặc version phù hợp, ghi migration rõ.

### 15.5. Deprecate mà không có replacement

Consumer nhận cảnh báo nhưng không biết chuyển sang đâu.

**Cách xử lý:** công bố replacement, ví dụ, migration guide và thời hạn.

### 15.6. Dựa vào telemetry ngắn hạn

Không thấy request trong vài tuần rồi xóa endpoint, dù một đối tác chỉ chạy cuối quý.

**Cách xử lý:** xem chu kỳ vận hành, registry và xác nhận owner; chọn thời gian quan sát phù hợp.

### 15.7. Contract tests chỉ test fixture tự tạo

Test response literal không gọi provider hoặc serializer nên vẫn pass khi endpoint thực tế trả field khác.

**Cách xử lý:** kiểm tra handler/provider thực, schema artifact và consumer verification.

### 15.8. Giữ API cũ nhưng không giữ semantics

Alias cũ vẫn tồn tại nhưng default/error/side effect đã đổi.

**Cách xử lý:** compatibility phải bảo vệ behavior cần thiết, không chỉ tên và kiểu.

### 15.9. Compatibility layer trở thành nơi chứa business logic mới

Adapter cũ bắt đầu tự tính giá, sửa trạng thái hoặc quyết định quyền truy cập.

**Cách xử lý:** giữ adapter ở vai trò mapping; business rule thuộc domain/application owner. Đặt thời hạn và test riêng cho compatibility layer.

## 16. Quy trình review một thay đổi public API

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi API"] --> B["Xác định public surface và consumer"]
    B --> C["So sánh contract cũ/mới"]
    C --> D["Đánh giá source, wire, behavior, data, operation"]
    D --> E{"Có breaking change?"}
    E -- "Không" --> F["Kiểm tra strict parser, enum và behavior"]
    E -- "Có" --> G["Thiết kế version/deprecation/migration"]
    F --> H["Contract tests và schema validation"]
    G --> H
    H --> I["Pilot/canary và telemetry"]
    I --> J{"Consumer chuyển đổi an toàn?"}
    J -- "Chưa" --> K["Giữ compatibility, sửa migration"]
    K --> I
    J -- "Có" --> L["Phát hành và theo dõi"]
    L --> M["Loại bỏ legacy theo policy"]
~~~

### Bước 1 — Xác định public surface

Liệt kê endpoint, method, field, event, schema, auth, default, error và operational limits mà consumer quan sát.

### Bước 2 — Xác định consumer

Tìm caller nội bộ, partner, SDK, webhook subscriber, scheduled importer và consumer ít hoạt động. Đánh dấu phần chưa biết.

### Bước 3 — So sánh hợp đồng cũ/mới

Không chỉ diff OpenAPI/TypeScript type. Xem behavior, default, ordering, error, time, currency, idempotency và security.

### Bước 4 — Phân loại compatibility

Ghi rõ source, wire, behavior, data và operational compatibility. Nếu chưa thể kết luận, xem là rủi ro cần xác minh.

### Bước 5 — Chọn chiến lược

- Giữ contract và thêm capability;
- Alias/deprecation;
- Expand–migrate–contract;
- Version mới;
- Compatibility adapter;
- Breaking change khẩn cấp có mitigation.

### Bước 6 — Viết tests và migration guide

Chạy provider tests, consumer contract tests, schema validation và integration tests. Ghi rõ before/after.

### Bước 7 — Pilot và rollout

Chọn consumer đại diện, theo dõi lỗi, canary và có rollback/roll-forward plan.

### Bước 8 — Contract legacy có kiểm soát

Chỉ xóa phần cũ khi điều kiện hỗ trợ đã được đáp ứng và có người chịu trách nhiệm xác nhận.

## 17. Chỉ số theo dõi compatibility

| Bằng chứng/chỉ số | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **Request count theo client/version** | Consumer nào còn dùng contract cũ? | Không thấy traffic không chứng minh đã ngừng dùng |
| **Tỷ lệ lỗi theo version** | Version mới có làm consumer lỗi tăng? | Cần phân loại lỗi từ client/server |
| **Unknown enum/field frequency** | Consumer có gặp giá trị chưa hỗ trợ? | Logging có thể thiếu hoặc bị sampling |
| **Deprecated endpoint usage** | Consumer đã chuyển chưa? | Consumer theo mùa cần thời gian quan sát dài |
| **SDK adoption** | Client đã nâng version? | User-Agent/version có thể không đáng tin |
| **Contract verification status** | Provider còn đáp ứng consumer contracts? | Chỉ bao phủ consumer đã đăng ký |
| **Webhook delivery/retry** | Consumer xử lý event schema mới? | Delivery thành công chưa chắc business processing thành công |
| **Migration completion** | Consumer owner đã xác nhận? | Cần xác minh cả consumer không có owner |
| **Compatibility adapter usage** | Legacy path còn được gọi? | Adapter có thể được dùng qua nhiều tầng |
| **Support incidents** | Thay đổi có gây lỗi tích hợp? | Incident reporting có độ trễ |
| **Data mismatch giữa alias** | Dual-field mapping có nhất quán? | Cần kiểm tra source of truth |
| **Version maintenance cost** | Bao nhiêu effort duy trì version song song? | Cần kết hợp với giá trị business và obligation |

Không dùng một metric đơn lẻ để quyết định xóa API. Hãy kết hợp telemetry, registry, xác nhận consumer và nghĩa vụ hỗ trợ.

## 18. Tình huống thực hành

### Tình huống A — Đổi tên JSON field

API đổi customerId thành id; tất cả test nội bộ pass.

**Gợi ý:** xem đây là breaking wire change nếu field cũ bị xóa. Expand bằng alias, xác định consumer, contract tests và deprecation window trước khi remove.

### Tình huống B — Thêm enum status

Server thêm "refunded" vào response enum. Client TypeScript có exhaustive switch.

**Gợi ý:** thêm unknown-value handling hoặc version/contract phù hợp; kiểm tra consumer thực tế. Additive enum không luôn an toàn.

### Tình huống C — Đổi default sort

API vẫn trả cùng fields nhưng mặc định chuyển từ createdAt desc sang createdAt asc.

**Gợi ý:** behavioral breaking change. Giữ default cũ và thêm sort option, hoặc version contract nếu cần đổi mặc định.

### Tình huống D — Thêm request field bắt buộc

Server bắt đầu yêu cầu region; client cũ không gửi.

**Gợi ý:** expand bằng optional/default tương thích nếu nghiệp vụ cho phép, thu thập dữ liệu, migrate client, rồi mới xem xét required trong major release.

### Tình huống E — Đổi semantics payment status

paid trước đây có nghĩa authorized, giờ có nghĩa captured.

**Gợi ý:** không giữ cùng status name với nghĩa mới. Tạo status/event rõ ràng, migration và consumer verification.

### Tình huống F — SDK đổi method

SDK bỏ getCustomer và chỉ còn fetchCustomer.

**Gợi ý:** giữ alias deprecated trong compatibility window; update docs/changelog và phát major version khi removal.

### Tình huống G — Không thấy traffic endpoint cũ

Endpoint không có request trong 45 ngày, nhưng một partner chạy batch theo quý.

**Gợi ý:** telemetry chưa đủ. Xem lịch vận hành, integration owner và thời gian quan sát trước khi sunset.

### Tình huống H — Thêm response field nhưng partner parser strict

Partner dùng schema additionalProperties: false nên reject response mới.

**Gợi ý:** kiểm tra consumer contract trước khi coi additive field là safe. Có thể dùng version/opt-in representation hoặc phối hợp partner nâng schema.

### Tình huống I — Webhook event được replay

Consumer replay event cũ sau khi producer đổi schema.

**Gợi ý:** giữ reader/upcaster cho payload cũ, event version và idempotency. Không chỉ test event mới.

### Tình huống J — Xóa field nhạy cảm

Field response cũ làm lộ thông tin không còn được phép chia sẻ.

**Gợi ý:** security/privacy có thể yêu cầu breaking change nhanh. Ưu tiên giảm exposure, đánh giá threat, thông báo và hỗ trợ migration phù hợp; không giữ dữ liệu nhạy cảm chỉ vì compatibility.

### Tình huống K — Database column rename

Migration đổi customer_id thành id, trong khi một đối tác đọc database view.

**Gợi ý:** schema DB/view là public contract đối với partner. Dùng expand–migrate–contract, view/alias tương thích và xác minh consumer trước khi drop cột.

### Tình huống L — Thêm optional field nhưng đổi default

Server thêm includeArchived với default true, trong khi trước đây endpoint chỉ trả active records.

**Gợi ý:** thay đổi default làm behavioral break. Giữ default cũ hoặc tạo option mới có default tương thích; document semantics.

## 19. Checklist giữ tương thích API công khai

- [ ] Đã xác định boundary công khai và consumer có thể nằm ngoài repository.
- [ ] Đã liệt kê endpoint, field, method, event, file format, auth, error và default.
- [ ] Đã phân biệt source, binary, wire, behavioral, data và operational compatibility.
- [ ] Đã kiểm tra breaking change về kiểu dữ liệu, enum, đơn vị, timing, ordering và retry.
- [ ] Đã xem strict parser, exhaustive switch và schema đóng của consumer.
- [ ] Đã không giả định "thêm field/enum" luôn tương thích.
- [ ] Đã so sánh contract cũ/mới và ghi semantics rõ.
- [ ] Đã chọn additive change, alias, deprecation hoặc version mới có lý do.
- [ ] Đã có migration guide với before/after, deadline và cách xác minh.
- [ ] Đã có consumer-driven contract tests hoặc cách xác nhận consumer tương đương.
- [ ] Đã test provider serialization/handler thật, không chỉ fixture tự tạo.
- [ ] Đã có expand–migrate–contract nếu cần chuyển đổi nhiều giai đoạn.
- [ ] Đã xem consumer ít traffic, chạy theo lịch hoặc chưa xác định owner.
- [ ] Đã có rollout, canary, rollback/roll-forward và observability.
- [ ] Đã xác định compatibility window theo SLA, release cycle và risk.
- [ ] Đã giữ semantics của event cũ cho replay hoặc có upcaster.
- [ ] Đã kiểm tra security/privacy và không giữ dữ liệu nguy hiểm chỉ vì compatibility.
- [ ] Đã có owner và điều kiện loại bỏ legacy alias/version.

### Ghi nhớ

**API công khai là hợp đồng với những consumer mà producer có thể không nhìn thấy.** Đổi tên field, thêm enum, đổi default, đơn vị, status semantics, auth hoặc event timing đều có thể phá tích hợp dù code nội bộ compile và test xanh. Hãy xác định public surface, phân loại source/wire/behavior/data compatibility, tìm consumer qua registry và telemetry, rồi chọn additive change, alias, deprecation hoặc version mới. Khi cần chuyển đổi, dùng **expand–migrate–contract**, contract tests, migration guide, pilot và thời hạn hỗ trợ có owner. Chỉ loại bỏ hợp đồng cũ khi có đủ bằng chứng và đã xem cả consumer ít hoạt động, event replay, security và rollback. **Giữ tương thích không có nghĩa không bao giờ thay đổi; đó là thay đổi có lộ trình để consumer có thể chuyển đổi an toàn.**
