# Kiểm tra tác động tới tuần tự hóa, ánh xạ dữ liệu và cấu hình

Một nhóm refactor Customer để thay primitive bằng value object, đổi tên field và gom mapping vào adapter. Unit tests đều pass. Nhưng sau triển khai, API trả JSON khác trước, ORM không đọc được một số row cũ và production không khởi động vì environment variable đã đổi.

Đây là rủi ro thường bị bỏ sót khi tái cấu trúc code smell: **cấu trúc nội bộ có thể thay đổi nhưng dữ liệu qua ranh giới hệ thống vẫn phải giữ đúng hợp đồng**. Serialization, mapping và configuration thường ít xuất hiện trong unit tests nhưng ảnh hưởng trực tiếp đến API consumer, database, message broker, file lưu trữ và môi trường triển khai.

Bài học thuộc chương **Rủi ro và đánh đổi** của module Code Smell. Ta sẽ nhận diện các boundary trước khi refactor, phân biệt model nội bộ với schema bên ngoài, kiểm tra tương thích dữ liệu cũ/mới, bảo vệ default/null/enum semantics và triển khai thay đổi cấu hình theo lộ trình.

**Đổi tên class hoặc field không chỉ là thao tác nội bộ nếu tên đó xuất hiện trong JSON, database, event, cache key hoặc configuration.** Trước khi thay đổi, cần xác định nơi dữ liệu được ghi, đọc và tiêu thụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tìm serialization, mapping và configuration boundary liên quan đến code đang refactor.
2. Phân biệt domain model, DTO, persistence schema và external contract.
3. Đánh giá tác động của đổi tên field, kiểu dữ liệu, nullability, enum và default.
4. Lập kế hoạch tương thích khi có dữ liệu cũ hoặc consumer triển khai lệch phiên bản.
5. Kiểm tra ORM mapping, JSON serialization, message schema và configuration binding.
6. Thiết kế characterization, contract, integration và migration tests phù hợp.
7. Chọn rollout, expand/contract hoặc adapter để giảm rủi ro.

## 1. Bản chất rủi ro ở boundary dữ liệu

Ứng dụng trao đổi dữ liệu với HTTP API/client, database/ORM, event broker, cache, file import/export, environment variables, secret store, feature flags, batch jobs và hệ thống tích hợp cũ.

Một field có thể chỉ là property nội bộ trong domain nhưng trở thành JSON key, database column, message attribute hoặc config key khi đi qua adapter.

### 1.1. Các lớp dữ liệu không nên bị đồng nhất

| Lớp | Ví dụ | Ai phụ thuộc? |
| --- | --- | --- |
| Domain model | CustomerId, EmailAddress | Quy tắc nghiệp vụ và use case |
| API DTO | customer_id, email | Client, SDK và API consumer |
| Persistence model | customer_id column | Database/schema và migration |
| Event schema | customerId, emailAddress | Consumer của event |
| Configuration | PAYMENT_TIMEOUT_MS | Runtime, deployment và operator |

Các lớp có thể có field giống nhau nhưng không nhất thiết phải là cùng một class. Dùng một model cho tất cả có thể khiến refactor nội bộ vô tình thay đổi external contract.

### 1.2. Mapping là một boundary có chủ đích

~~~typescript
type Customer = {
  id: CustomerId;
  email: EmailAddress;
};

type CustomerResponse = {
  customer_id: string;
  email: string;
};

function toResponse(customer: Customer): CustomerResponse {
  return {
    customer_id: customer.id.value,
    email: customer.email.value
  };
}
~~~

Mapping bảo vệ API contract khỏi cách domain model được tổ chức. Nếu xóa mapper và serialize domain object trực tiếp, đổi tên hoặc cấu trúc class có thể làm response đổi ngoài ý muốn.

## 2. Serialization: tên và kiểu dữ liệu có thể là contract

Serialization chuyển object thành dạng truyền tải/lưu trữ như JSON, XML, protobuf, Avro hoặc binary format. Rủi ro khi refactor gồm đổi tên property, camelCase/snake_case, string sang number/object, null thành omitted field, default, enum name/ordinal, date format, tiền/tỷ lệ và field bắt buộc.

### 2.1. Đổi tên field

API cũ:

~~~json
{
  "customer_id": "C-101",
  "display_name": "Lan"
}
~~~

Domain model sau refactor có thể dùng id và name. Nếu serializer tự suy key từ property, response có thể đổi thành:

~~~json
{
  "id": "C-101",
  "name": "Lan"
}
~~~

Đây có thể là breaking change với client đang đọc customer_id và display_name. Giữ DTO/mapper hoặc khai báo serialization name tường minh để domain rename không làm đổi API.

### 2.2. Null, missing và empty không tương đương

~~~json
{ "display_name": null }
~~~

~~~json
{}
~~~

~~~json
{ "display_name": "" }
~~~

Tùy contract, null có thể là trường hiện diện nhưng không có giá trị; missing có thể là không yêu cầu cập nhật; empty là string có độ dài bằng không. Trong PATCH, missing có thể là unchanged, null là clear và empty là set empty. Không gộp chúng nếu API phân biệt.

### 2.3. Default value có thể thay đổi behavior

Một property mới có default ACTIVE có thể làm dữ liệu cũ được diễn giải khác. Boolean thiếu field có thể được parse thành false, trong khi nghiệp vụ cần Unknown.

Đừng dùng default để che dữ liệu thiếu nếu thiếu dữ liệu là lỗi cần phát hiện. Kiểm tra serializer/deserializer khi field vắng mặt, null hoặc sai kiểu.

## 3. Enum và giá trị persisted

Enum có thể được serialize dưới dạng tên string hoặc numeric ordinal.

### 3.1. String enum

~~~typescript
enum PaymentState {
  Pending = "PENDING",
  Paid = "PAID",
  Declined = "DECLINED"
}
~~~

Nếu database/event lưu DECLINED rồi refactor đổi thành REJECTED, dữ liệu cũ và consumer cũ có thể không parse được. Có thể giữ wire value ổn định trong khi đổi tên symbol nội bộ. Phải xác nhận serializer dùng explicit value hay enum member name.

### 3.2. Numeric ordinal

Nếu enum được lưu bằng số thứ tự, chèn member ở giữa có thể làm giá trị cũ trỏ sang trạng thái khác. Với persisted/external enum, ưu tiên mã ổn định được khai báo rõ; không dựa vào vị trí trong source.

### 3.3. Unknown enum value

Consumer có thể nhận enum mới từ producer triển khai nhanh hơn. Cần quyết định từ chối payload, giữ raw value để forward, ánh xạ sang Unknown, dead-letter message hoặc fallback có semantics rõ.

Không âm thầm map trạng thái thanh toán không biết thành Paid, Active hoặc trạng thái thành công.

## 4. Mapping database và ORM

Refactor có thể đổi class, constructor hoặc value object trong domain, trong khi schema database vẫn phải giữ nguyên.

Rủi ro thường gặp:

- ORM dựa trên tên property tự đổi column mapping;
- embedded/value object thay đổi cấu trúc cột;
- lazy/eager loading đổi behavior;
- nullable field thành NOT NULL;
- enum mapping đổi string/ordinal;
- decimal precision/scale thay đổi;
- timezone/date type thay đổi;
- relationship/cascade behavior đổi;
- constructor/private setter làm ORM không materialize được entity.

### 4.1. Giữ mapping tường minh

~~~typescript
type CustomerRow = {
  customer_id: string;
  display_name: string | null;
};

function toDomain(row: CustomerRow): Customer {
  return Customer.reconstitute({
    id: CustomerId.from(row.customer_id),
    displayName: row.display_name
  });
}

function toRow(customer: Customer): CustomerRow {
  return {
    customer_id: customer.id.value,
    display_name: customer.displayName
  };
}
~~~

Mapper tách persistence schema khỏi domain representation. Đổi tên property nội bộ không nhất thiết đổi tên column.

### 4.2. Kiểm tra decimal và đơn vị

Tiền có thể lưu bằng integer minor units hoặc decimal với precision/scale cụ thể. Refactor từ integer cents sang floating-point có thể gây sai số. Field amount không nói rõ currency hoặc đơn vị.

Trước khi đổi kiểu, xác định currency/minor unit, rounding mode, precision/scale, null/default semantics, dữ liệu historical và cách API/event biểu diễn amount. Không coi thay đổi type là refactoring thuần nếu persisted data thay đổi.

### 4.3. Transaction và write behavior

Mapper mới có thể làm save order trước line items hoặc đổi cascade. Test chỉ kiểm tra object trả về có thể không phát hiện thay đổi transaction. Integration tests nên xác minh constraint, rollback, ordering và dữ liệu đọc lại trong database tương thích.

## 5. Event và message schema

Event thường được consumer lưu trữ hoặc xử lý bất đồng bộ. Đổi tên field, enum, topic hoặc event version có thể gây lỗi sau khi producer deploy.

~~~json
{
  "event_type": "OrderPaid",
  "order_id": "O-101",
  "amount_minor": 12500
}
~~~

Producer đổi amount_minor thành nested object amount.value có thể làm consumer cũ bỏ qua hoặc reject message.

### 5.1. Tương thích tiến và lùi

- Backward compatibility: consumer mới đọc được dữ liệu do producer cũ tạo.
- Forward compatibility: consumer cũ xử lý được dữ liệu do producer mới tạo trong giới hạn schema.
- Full compatibility: đáp ứng cả hai hướng theo quy tắc schema registry.

Không mặc định thêm field luôn an toàn. Field required, enum mới, union mới hoặc thay semantics có thể phá consumer.

### 5.2. Versioning và dual-read/dual-write

Khi thay schema, có thể nâng consumer để đọc cả field cũ và mới; producer phát field mới và giữ field cũ tạm thời; theo dõi consumer adoption; ngừng field cũ sau thời gian tương thích; rồi xóa fallback ở đợt riêng.

Dual-write có rủi ro hai field lệch nhau. Cần một nguồn dữ liệu canonical, consistency tests và thời hạn loại bỏ.

### 5.3. Idempotency và replay

Event có thể được replay hoặc xử lý nhiều lần. Refactor mapping không được vô tình đổi event ID, idempotency key hoặc semantics deduplication. Kiểm tra consumer khi nhận lại cùng event và khi event đến sai thứ tự nếu hệ thống cho phép.

## 6. Configuration là một contract vận hành

Configuration gồm environment variable, secret name, feature flag và config file key. Chúng được deployment pipeline, operator hoặc service khác sử dụng.

~~~text
PAYMENT_TIMEOUT_MS=3000
PAYMENT_RETRY_LIMIT=2
PAYMENT_PROVIDER=legacy
~~~

Nếu refactor đổi PAYMENT_TIMEOUT_MS thành PAYMENT_REQUEST_TIMEOUT_MS, deployment hiện tại có thể không cấp key mới. App có thể dùng default khác mà vẫn khởi động thành công.

### 6.1. Lập bảng mapping config cũ và mới

| Config cũ | Config mới | Tác động cần kiểm tra |
| --- | --- | --- |
| PAYMENT_TIMEOUT_MS | PAYMENT_REQUEST_TIMEOUT_MS | Đơn vị và default |
| PAYMENT_RETRY_LIMIT | PAYMENT_MAX_ATTEMPTS | Có tính lần gọi đầu không |
| PAYMENT_PROVIDER | PAYMENT_ADAPTER | Giá trị enum và fallback |
| CUSTOMER_CACHE_TTL | CUSTOMER_CACHE_TTL_SECONDS | Đơn vị thời gian |
| ORDER_FEATURE_ENABLED | CHECKOUT_ENABLED | Flag rollout và default |

Tên chỉ là ví dụ. Khi đổi key, giữ alias/deprecation nếu nhiều deployment không thể cập nhật cùng lúc.

### 6.2. Đơn vị và kiểu dữ liệu

Timeout 3000 có thể là milliseconds hoặc seconds. Retry limit có thể là số lần retry thêm hay tổng số attempt. Boolean "false" là string nếu parser không chuyển đổi đúng.

Parse config tại startup, validate range và báo lỗi rõ. Không dùng fallback âm thầm cho config bắt buộc.

### 6.3. Secret và bảo mật

Khi đổi config key chứa secret, không log giá trị secret; cập nhật secret manager và deployment manifests; xác minh quyền truy cập; tránh ghi secret vào snapshot/test artifact; hỗ trợ rotation nếu có; không giữ fallback sang secret cũ vô thời hạn.

Configuration compatibility là cả contract vận hành và security boundary.

## 7. Migration dữ liệu và rollout theo giai đoạn

Nếu refactor thay đổi persisted representation hoặc external schema, cần kế hoạch tương thích.

### 7.1. Expand–migrate–contract

1. Expand: thêm schema/field mới mà vẫn hỗ trợ field cũ.
2. Migrate: chuyển dữ liệu cũ và cập nhật consumer/producer theo từng bước.
3. Verify: đối chiếu số lượng, null, default và semantics.
4. Contract: chỉ xóa field cũ sau khi không còn consumer hoặc dữ liệu phụ thuộc.

Không chạy migration destructive trước khi xác minh backup, rollback/forward-fix và deploy order.

### 7.2. Dual-read

Đọc field mới trước, fallback sang field cũ khi chưa migrate. Phải định nghĩa rõ trường hợp cả hai cùng tồn tại nhưng khác giá trị.

~~~typescript
function readDisplayName(row: {
  display_name_v2?: string | null;
  display_name?: string | null;
}): string | null {
  if (row.display_name_v2 !== undefined) {
    return row.display_name_v2;
  }

  return row.display_name ?? null;
}
~~~

Đây chỉ là minh họa. Không dùng nullish coalescing nếu semantics của null và missing khác nhau theo schema. Ghi metric về số record còn fallback, nhưng không log dữ liệu cá nhân.

### 7.3. Backfill và kiểm chứng dữ liệu

Migration cần xác định số record dự kiến, cách xử lý null/empty/invalid, uniqueness và foreign key, cập nhật đồng thời, idempotency/resumability, cách phát hiện record lỗi và điều kiện hoàn tất/đối soát.

Refactor code không tự bảo đảm dữ liệu cũ hợp lệ với model mới.

## 8. Compatibility tests cần có

| Boundary | Test cần cân nhắc |
| --- | --- |
| JSON/API | Golden response, schema validation, null/missing/empty, enum values |
| Database/ORM | Read old rows, write new rows, mapping, constraints, transaction |
| Event/message | Schema compatibility, unknown fields/enums, replay/idempotency |
| Config | Missing key, old alias, default, type, range, unit |
| Cache | Key format, value serialization, TTL và version |
| File import/export | Header, encoding, date/decimal format, optional columns |
| External SDK | Request mapping, response mapping, error translation |

### 8.1. Contract test cho JSON

~~~typescript
it("keeps the public customer response shape", () => {
  const response = toResponse(customerFixture);

  expect(response).toEqual({
    customer_id: "C-101",
    display_name: "Lan"
  });
});
~~~

Expected cần phản ánh API contract được công bố. Nếu schema có nhiều version, test từng version còn được hỗ trợ.

### 8.2. Test dữ liệu cũ

Dùng fixture đại diện từ schema cũ hoặc migration test database. Kiểm tra deserialization/materialization và behavior sau khi load, không chỉ mapper với object mới trong memory.

### 8.3. Test config

~~~typescript
it("accepts the legacy timeout key during migration", () => {
  const config = parsePaymentConfig({
    PAYMENT_TIMEOUT_MS: "3000"
  });

  expect(config.timeoutMs).toBe(3000);
});
~~~

Thêm ca key mới, cả hai key cùng tồn tại, key thiếu, value không parse được và value ngoài range. Nếu alias có ưu tiên, test rõ precedence.

## 9. Ví dụ: refactor value object nhưng giữ API và database

Giả sử domain đổi từ:

~~~typescript
type CustomerBefore = {
  customerId: string;
  email: string;
};
~~~

sang:

~~~typescript
type CustomerAfter = {
  id: CustomerId;
  email: EmailAddress;
};
~~~

Không cần thay đổi external JSON hoặc database column. Giữ DTO và row mapping:

~~~typescript
type CustomerDto = {
  customer_id: string;
  email: string;
};

type CustomerRow = {
  customer_id: string;
  email_address: string;
};

function toDto(customer: CustomerAfter): CustomerDto {
  return {
    customer_id: customer.id.value,
    email: customer.email.value
  };
}

function toRow(customer: CustomerAfter): CustomerRow {
  return {
    customer_id: customer.id.value,
    email_address: customer.email.value
  };
}
~~~

Kiểm tra API response vẫn có key/format cũ; database column map đúng; row cũ materialize được; validation không từ chối historical data ngoài kế hoạch; event consumer vẫn nhận schema được hỗ trợ; config/serializer không phụ thuộc tên property nội bộ.

Nếu mục tiêu thực sự là đổi API/schema, đó là contract migration, không chỉ refactoring nội bộ. Cần versioning, deprecation, consumer coordination và rollout plan.

## 10. Những sai lầm thường gặp

- Serialize thẳng domain entity khiến đổi tên property làm đổi API.
- Dùng cùng một class cho domain, database row và API response tạo coupling giữa lifecycle.
- Đổi enum ordinal khiến dữ liệu cũ trỏ sang trạng thái khác.
- Gộp null, missing và empty khiến PATCH xóa dữ liệu ngoài ý muốn.
- Đổi default mà không kiểm tra dữ liệu cũ làm thay đổi semantics.
- Rename config key không alias khiến deployment rơi vào default nguy hiểm.
- Mapper âm thầm trim, lowercase hoặc đổi timezone làm mất thông tin.
- Migration destructive quá sớm gây lỗi cho consumer chưa chuyển.
- Chỉ test object trong memory mà không test serializer/ORM/schema thật.
- Cho rằng rollback code tự đảo được migration hoặc event đã phát.

## 11. Quy trình đánh giá rủi ro trước khi refactor

1. Liệt kê boundary: JSON/API, database, events, cache, files, config và external SDK.
2. Truy vết producer/consumer: ai ghi, ai đọc, version nào đang chạy, consumer ngoài repository.
3. Ghi schema hiện tại: field names, types, nullability, defaults, enum values, units và date formats.
4. Xác định thay đổi dự kiến: domain rename, value object, mapper, serialization rule hay external contract.
5. Phân loại compatibility: backward, forward, full hay breaking change.
6. Viết contract tests, integration tests, old-data fixtures, config parsing và failure cases.
7. Chọn rollout: adapter, alias, expand–migrate–contract, versioning hoặc coordinated deployment.
8. Đặt quan sát: theo dõi fallback, parse failures và consumer errors mà không log dữ liệu nhạy cảm.
9. Loại bỏ legacy path chỉ khi xác minh không còn consumer/dữ liệu cần nó.
10. Đối soát sau triển khai: đọc lại dữ liệu, kiểm tra event/API và theo dõi lỗi.

## 12. Bài tập tình huống

### Bài A — Rename property làm API đổi key

Domain class đổi displayName thành name. Serializer tự suy key và client cũ không đọc được response.

**Hướng phân tích:** Tách DTO hoặc khai báo wire name tường minh. Thêm contract test và chỉ version API nếu external contract thực sự cần đổi.

### Bài B — ORM không materialize được value object

Refactor thay string field bằng EmailAddress có private constructor. ORM không tạo được entity từ row cũ.

**Hướng phân tích:** Dùng persistence mapper/factory hoặc converter phù hợp. Test materialization từ schema thật; không làm domain constructor public chỉ để chiều ORM nếu điều đó phá invariant.

### Bài C — Enum persisted bằng ordinal

Team chèn Refunded vào giữa enum PaymentStatus. Row cũ có ordinal 2 nay được hiểu thành trạng thái khác.

**Hướng phân tích:** Xác định dữ liệu đã lưu, chuyển sang explicit stable value và migration có đối soát. Không chỉ reorder source và deploy.

### Bài D — Null bị đổi thành empty

API PATCH trước đây dùng null để clear và missing để unchanged. Refactor mapper gộp cả hai thành empty string.

**Hướng phân tích:** Khôi phục ba semantics rõ ràng; test missing/null/empty và xác minh không xóa dữ liệu ngoài ý muốn.

### Bài E — Đổi config timeout

Code mới đọc PAYMENT_REQUEST_TIMEOUT_MS, deployment cũ chỉ cấp PAYMENT_TIMEOUT_MS.

**Hướng phân tích:** Hỗ trợ alias tạm thời, xác định precedence, cập nhật deployment/secret configuration, validate đơn vị và theo dõi fallback trước khi xóa key cũ.

### Bài F — Event consumer triển khai chậm

Producer đổi amount_minor thành nested amount, nhưng một consumer cũ vẫn đang chạy.

**Hướng phân tích:** Thêm schema version hoặc dual-read/dual-write có thời hạn. Kiểm tra consumer compatibility và chỉ ngừng field cũ sau khi xác nhận adoption.

### Bài G — Default mới làm thay đổi record cũ

Field isVerified thiếu trong row cũ được deserialize thành true theo default mới.

**Hướng phân tích:** Đây là thay đổi semantics nguy hiểm. Dùng trạng thái Unknown/explicit migration hoặc default an toàn theo domain; test record thiếu field.

### Bài H — Đổi decimal thành floating point

Refactor tiền từ decimal sang JavaScript number để đơn giản hóa code.

**Hướng phân tích:** Kiểm tra precision, currency, rounding và persisted representation. Không dùng floating point cho tiền nếu có thể gây sai số; cân nhắc integer minor units hoặc decimal type.

### Bài I — Cache key thay đổi

Rename domain type làm cache key đổi, khiến toàn bộ cache miss và tải tăng đột biến.

**Hướng phân tích:** Xem cache key là contract vận hành. Có thể hỗ trợ đọc key cũ trong thời gian chuyển, version key hoặc chấp nhận invalidation có kế hoạch và capacity review.

### Bài J — Migration đã chạy, code rollback

Schema đã drop cột cũ, nhưng release mới phải rollback về binary cũ vẫn đọc cột đó.

**Hướng phân tích:** Source rollback không đủ. Cần expand–contract để old/new binary cùng hoạt động trong rollout; nếu đã destructive, có thể cần forward-fix/restore theo kế hoạch dữ liệu.

## 13. Checklist review

- Đã liệt kê mọi serialization, persistence, event, cache, file và config boundary?
- Domain model có bị serialize trực tiếp thành external contract?
- Field name/type/nullability/default có thay đổi không?
- Enum dùng string hay ordinal; persisted value có ổn định?
- Mapping ORM và database column có được kiểm tra?
- Decimal, currency, timezone và date format có giữ semantics?
- Missing, null và empty có được phân biệt?
- Consumer cũ và deployment lệch version có tương thích?
- Config alias, precedence, unit và secret rotation có kế hoạch?
- Có fixture dữ liệu cũ và integration/contract tests?
- Migration có idempotent, resumable và có đối soát?
- Rollback source có an toàn với schema, event và side effect?
- Có thời hạn loại bỏ compatibility path và owner rõ?

Một nhận xét pull request có thể viết:

> **Dấu hiệu:** refactor Customer đổi string thành value object và rename property.
>
> **Rủi ro:** serializer/ORM có thể đổi JSON key hoặc column mapping; record cũ và client hiện tại có thể không tương thích.
>
> **Đề xuất:** giữ DTO và persistence mapper tường minh; dùng converter/factory cho value object; không đổi wire key trong refactor này.
>
> **Kiểm chứng:** contract test JSON, integration test đọc row cũ/ghi row mới, test enum/null/default và config binding.
>
> **Rollout:** nếu schema/API thực sự cần đổi, dùng versioning hoặc expand–migrate–contract với consumer adoption được theo dõi.
>
> **Tiêu chí:** domain được cải thiện nhưng external data contract và behavior được hỗ trợ vẫn giữ đúng.

## Kết luận

Refactoring có thể làm code nội bộ rõ hơn nhưng vẫn gây lỗi nếu thay đổi serialization, mapping hoặc configuration mà không nhận ra chúng là boundary contract. Tên field, enum, null/default, đơn vị, date format, ORM mapping và config key đều có thể được consumer hoặc dữ liệu lịch sử phụ thuộc.

Hãy truy vết nơi dữ liệu được ghi và đọc, tách domain model khỏi DTO/persistence schema khi cần, viết contract/integration tests và dùng rollout tương thích. Với schema thay đổi, cân nhắc expand–migrate–contract; với config rename, alias có thời hạn và startup validation; với enum, giữ stable values.

**Một refactoring an toàn giữ được ý nghĩa của dữ liệu qua mọi boundary được hỗ trợ, đồng thời cho phép cấu trúc nội bộ thay đổi độc lập.**
