# Nhận diện chuỗi giá trị rỗng làm bên gọi lặp lại kiểm tra phòng vệ

Một API tra cứu hồ sơ trả về **chuỗi rỗng** khi không tìm thấy tên khách hàng. Mọi caller phải tự viết:

~~~typescript
const name = profileService.getDisplayName(id);

if (name === "") {
  // Không có tên để hiển thị.
} else {
  render(name);
}
~~~

Một màn hình khác quên kiểm tra và hiển thị khoảng trống; một email template lại ghép chuỗi rỗng vào câu chào; một báo cáo tự thay bằng "N/A". Cùng một tình huống được xử lý khác nhau ở nhiều nơi vì **API không nói rõ chuỗi rỗng có nghĩa gì**.

Đây là dấu hiệu của một vấn đề trong **API và luồng xử lý**: API trả về một giá trị sentinel không đủ diễn đạt trạng thái, khiến bên gọi phải đoán hoặc lặp lại kiểm tra phòng vệ. Chuỗi rỗng có thể là dữ liệu hợp lệ, một giá trị mặc định, kết quả không tìm thấy, hoặc lỗi đã bị che đi. Nếu hợp đồng không phân biệt những ý nghĩa đó, caller sẽ tự xây các nhánh kiểm tra không nhất quán.

Bài học thuộc chương **API và luồng xử lý** của module Code Smell. Trọng tâm là **nhận diện chuỗi giá trị rỗng làm bên gọi lặp lại kiểm tra phòng vệ**. Ta sẽ phân biệt empty string với null, absence và lỗi; xác định nơi nên kiểm tra dữ liệu; chọn Option/Result, kiểu miền hoặc sentinel có nghĩa; và refactor mà vẫn giữ tương thích API.

**Không phải mọi chuỗi rỗng đều là smell.** Một trường ghi chú tùy chọn có thể hợp lệ khi người dùng xóa nội dung. Vấn đề xuất hiện khi một giá trị rỗng bị dùng để đại diện cho nhiều trạng thái, hoặc mọi caller phải biết một quy ước ngầm để dùng API an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện API trả chuỗi rỗng khiến caller phải kiểm tra phòng vệ ở nhiều nơi.
2. Phân biệt chuỗi rỗng hợp lệ, dữ liệu thiếu, không tìm thấy và lỗi xử lý.
3. Đánh giá hợp đồng trả về theo ngữ nghĩa của caller thay vì chỉ theo kiểu string.
4. Chọn Option, Result, discriminated union, value object hoặc sentinel có chủ đích.
5. Đặt validation tại ranh giới phù hợp và tránh kiểm tra lặp ở mọi tầng.
6. Viết test cho empty, whitespace, missing, malformed và lỗi tích hợp.
7. Chuyển API cũ sang hợp đồng rõ hơn mà không âm thầm phá consumer.

## 1. Vì sao chuỗi rỗng dễ gây hiểu nhầm?

Trong nhiều ngôn ngữ, chuỗi rỗng là một chuỗi hợp lệ có độ dài bằng 0. Nó vẫn là một giá trị string, không phải null, không phải undefined, và không tự mang ý nghĩa "không có kết quả".

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
| --- | --- | --- |
| Chuỗi rỗng | "" | Có giá trị string nhưng không có ký tự |
| Chuỗi chỉ có khoảng trắng | "   " | Có ký tự whitespace; có thể cần trim hoặc được giữ nguyên |
| Không có giá trị | null / undefined | Không có dữ liệu theo kiểu/hợp đồng |
| Không tìm thấy | Option.none() hoặc null theo contract | Truy vấn hợp lệ nhưng không có bản ghi |
| Lỗi | Result.err(...) hoặc exception | Không thể hoàn thành thao tác theo hợp đồng |
| Giá trị mặc định | "Chưa đặt tên" | Một nội dung hiển thị được chọn có chủ đích |
| Không áp dụng | NotApplicable | Trạng thái miền riêng, không phải dữ liệu thiếu |

Nếu API trả chuỗi rỗng cho cả "không tìm thấy", "không được phép xem", "lỗi dịch vụ" và "tên thật sự rỗng", caller không thể phân biệt các tình huống chỉ từ kết quả.

### 1.1. Kiểu dữ liệu không phải ngữ nghĩa

~~~typescript
function getDisplayName(id: string): string;
~~~

Chữ ký này chỉ nói hàm trả về string. Nó không trả lời:

- Có thể trả chuỗi rỗng không?
- Chuỗi rỗng có nghĩa không tìm thấy hay không có tên?
- Nếu ID sai thì ném lỗi, trả empty hay trả giá trị mặc định?
- Nếu kho dữ liệu không truy cập được thì caller nhận gì?
- Có đảm bảo kết quả đã trim hay không?

Nếu những quy tắc này chỉ nằm trong đầu người viết API, mỗi consumer phải tự suy luận.

### 1.2. Dấu hiệu trong caller

~~~typescript
const title = catalog.getTitle(productId);
if (title !== "") {
  showTitle(title);
}
~~~

~~~typescript
const email = customer.getEmail(customerId);
if (email === "") {
  return;
}
sendEmail(email);
~~~

~~~typescript
const label = settings.getLabel(key) || "Default";
~~~

Các đoạn code trên có thể cùng phản ánh một hợp đồng thiếu rõ ràng. Nhưng cần đọc ngữ cảnh: một caller có thể đang chủ động xử lý trường tùy chọn; caller khác đang che lỗi. **Lặp lại cùng một kiểm tra** là tín hiệu để điều tra, không phải bằng chứng tự động phải tạo abstraction.

## 2. Phân biệt empty, blank, missing và error

### 2.1. Empty string

Một chuỗi rỗng có độ dài bằng 0:

~~~typescript
"".length === 0; // true
~~~

Có thể hợp lệ cho trường như **ghi chú người dùng**, **mô tả tùy chọn** hoặc **nội dung đã xóa**. Nếu nghiệp vụ cho phép, đừng tự động đổi thành null hay từ chối.

### 2.2. Blank string

Một chuỗi có ký tự nhưng chỉ chứa whitespace:

~~~typescript
"   ".length > 0;          // true
"   ".trim().length === 0; // true
~~~

Nếu tên người dùng bắt buộc phải có ký tự hiển thị, chuỗi whitespace thường không hợp lệ. Nếu trường lưu nguyên văn nội dung, việc trim có thể làm mất ý nghĩa hoặc thay đổi dữ liệu.

Phải quyết định **trim ở boundary nào** và có lưu nguyên bản hay canonical form. Đừng rải kiểm tra trim trong mọi caller.

### 2.3. Missing value

Một trường không được gửi trong request khác với trường được gửi rõ ràng là chuỗi rỗng:

~~~json
{
  "displayName": ""
}
~~~

~~~json
{}
~~~

Trong API cập nhật, hai payload này có thể mang nghĩa:

- displayName rỗng: người dùng muốn xóa tên nếu cho phép.
- Không có displayName: người dùng không yêu cầu thay đổi trường.
- displayName null: người dùng muốn xóa hoặc đặt về trạng thái không có, tùy contract.

Nếu server tự gộp cả ba thành chuỗi rỗng, nó có thể xóa dữ liệu ngoài ý muốn.

### 2.4. Không tìm thấy

Một truy vấn hợp lệ có thể không tìm thấy hồ sơ. Đó không nhất thiết là lỗi hệ thống. API nên diễn đạt kết quả này rõ ràng, chẳng hạn:

~~~typescript
type LookupResult<T> =
  | { kind: "found"; value: T }
  | { kind: "not-found" };
~~~

### 2.5. Lỗi

Timeout, database unavailable, permission denied và dữ liệu hỏng có ý nghĩa khác nhau. Không nên trả chuỗi rỗng cho mọi lỗi vì caller sẽ tưởng đó là "không có nội dung".

Một API có thể dùng Result:

~~~typescript
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };
~~~

Khi có cả not-found và operational error, có thể lồng hoặc mở rộng union để thể hiện cả hai. Cần chọn hình dạng theo cách caller phải xử lý.

## 3. Ví dụ API cũ: empty string làm sentinel

Giả định hệ thống có dịch vụ đọc tên hiển thị:

- ID hợp lệ là chuỗi không trắng.
- Tên hiển thị có thể chứa Unicode và khoảng trắng bên trong.
- Tên hồ sơ bắt buộc có ít nhất một ký tự không phải whitespace.
- Nếu không có hồ sơ, kết quả là not-found.
- Nếu database lỗi, caller cần nhận biết lỗi vận hành.
- Dịch vụ không tự chọn nhãn UI như "Khách hàng"; đó là quyết định của presentation.

### 3.1. API cũ che trạng thái

~~~typescript
interface CustomerRow {
  id: string;
  displayName: string | null;
}

interface CustomerStore {
  findById(id: string): Promise<CustomerRow | null>;
}

class CustomerDirectoryBefore {
  constructor(private readonly store: CustomerStore) {}

  async getDisplayName(id: string): Promise<string> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return "";
    }

    return row.displayName;
  }
}
~~~

Hàm trả chuỗi rỗng khi:

1. Không có customer row.
2. Có row nhưng displayName là null.

Nếu store ném lỗi, lỗi vẫn nổi lên; nhưng chữ ký Promise<string> không nói rõ. Consumer thường phải biết thêm quy ước empty.

### 3.2. Caller tự diễn giải

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectoryBefore,
  id: string
): Promise<void> {
  const name = await directory.getDisplayName(id);

  if (name === "") {
    render("Khách hàng");
    return;
  }

  render(name);
}

async function sendGreeting(
  directory: CustomerDirectoryBefore,
  id: string
): Promise<void> {
  const name = await directory.getDisplayName(id);

  if (name === "") {
    return;
  }

  await sendEmail("Xin chào " + name);
}
~~~

Hai caller chọn cách xử lý khác nhau: một nơi hiển thị fallback, một nơi bỏ qua. Có thể đây là hai policy hợp lệ, nhưng caller đang phải **đoán chuỗi rỗng nghĩa là gì**. Nếu sau này API trả chuỗi rỗng vì lỗi parser hoặc quyền truy cập, cả hai có thể âm thầm hành xử sai.

### 3.3. Sơ đồ luồng cũ

~~~mermaid
flowchart TD
  STORE["CustomerStore"] --> API["getDisplayName(): string"]
  API --> EMPTY["Trả chuỗi rỗng cho nhiều trạng thái"]
  EMPTY --> A["Caller A: fallback"]
  EMPTY --> B["Caller B: return"]
  EMPTY --> C["Caller C: kiểm tra length"]
~~~

Mỗi caller tự diễn giải cùng một sentinel. Đây là nơi phát sinh inconsistency và lặp defensive checks.
## 11. Kiểm thử hợp đồng để ngăn sentinel mơ hồ quay lại

Test nên kiểm tra ý nghĩa của từng trạng thái, không chỉ so sánh string output.

### 11.1. Ma trận test cho lookup

| Tình huống | Dữ liệu store | Kết quả mong đợi |
| --- | --- | --- |
| Tìm thấy tên hợp lệ | Row có displayName | found với tên |
| Không có row | null | not-found |
| Row có tên null | null field | Theo contract: not-found hoặc lỗi dữ liệu |
| Row có tên rỗng | "" | Từ chối nếu invariant tên không rỗng |
| Row có whitespace | "   " | Từ chối/chuẩn hóa theo contract |
| ID rỗng | Input sai | invalid-id |
| Database timeout | Store reject | unavailable/error, không phải not-found |

### 11.2. Test API không dùng empty làm not-found

~~~typescript
describe("CustomerDirectoryAfter", () => {
  it("returns found for a valid name", async () => {
    const store: CustomerStore = {
      findById: async () => ({
        id: "C-1",
        displayName: "Lan"
      })
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-1"))
      .resolves.toEqual({
        kind: "some",
        value: "Lan"
      });
  });

  it("returns none when the row is missing", async () => {
    const store: CustomerStore = {
      findById: async () => null
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-404"))
      .resolves.toEqual({ kind: "none" });
  });

  it("does not convert store failures into none", async () => {
    const store: CustomerStore = {
      findById: async () => {
        throw new Error("DATABASE_UNAVAILABLE");
      }
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-1"))
      .rejects.toThrow("DATABASE_UNAVAILABLE");
  });
});
~~~

Test thứ ba bảo vệ điểm quan trọng: lỗi hạ tầng không được giả làm not-found.

### 11.3. Test whitespace theo invariant

~~~typescript
describe("NonBlankName", () => {
  it("trims surrounding whitespace", () => {
    expect(NonBlankName.create("  Lan  ").value)
      .toBe("Lan");
  });

  it("rejects an empty value", () => {
    expect(() => NonBlankName.create(""))
      .toThrow("INVALID_DISPLAY_NAME");
  });

  it("rejects whitespace only", () => {
    expect(() => NonBlankName.create("   "))
      .toThrow("INVALID_DISPLAY_NAME");
  });
});
~~~

Nếu hệ thống cần giữ whitespace gốc, test phải phản ánh lựa chọn đó. Không áp dụng trim toàn cục chỉ vì một ví dụ tên người dùng.

### 11.4. Test trường tùy chọn được phép rỗng

~~~typescript
it("allows an explicitly empty note", () => {
  const update: FieldUpdate<string> = {
    kind: "set",
    value: ""
  };

  expect(update).toEqual({
    kind: "set",
    value: ""
  });
});
~~~

Test này ngăn việc vô tình coi empty là invalid cho mọi trường string. Invariant phụ thuộc ngữ nghĩa field, không phải chỉ kiểu primitive.

## 12. Những lỗi thiết kế thường gặp

### 12.1. Dùng falsy check cho mọi giá trị

~~~typescript
if (!value) {
  // ...
}
~~~

Trong JavaScript/TypeScript, điều kiện này gộp chuỗi rỗng, 0, false, null và undefined. Nếu số 0 hoặc false là giá trị hợp lệ, logic sẽ sai. Dùng kiểm tra tường minh theo contract.

### 12.2. Dùng toán tử || thay cho nullish coalescing

~~~typescript
const label = suppliedLabel || "Mặc định";
~~~

Đoạn này thay fallback khi suppliedLabel là chuỗi rỗng, 0 hoặc false. Nếu chỉ muốn fallback khi null/undefined, có thể dùng:

~~~typescript
const label = suppliedLabel ?? "Mặc định";
~~~

Toán tử nullish không giải quyết hợp đồng mơ hồ; nó chỉ phân biệt nullish với các giá trị khác.

### 12.3. Trim ở mọi nơi

Nếu controller, use case, repository và presenter đều trim cùng chuỗi, có thể tạo nhiều phiên bản dữ liệu và khó biết canonical form ở đâu. Chọn một boundary chuẩn hóa theo miền và giữ raw input nếu cần audit.

### 12.4. Trả "N/A" hoặc "-" từ domain

Đó thường là presentation choice. Domain nên biểu diễn not-found/absent rõ ràng; UI hoặc report quyết định hiển thị "N/A", dấu gạch ngang hay thông báo khác.

### 12.5. Bắt mọi exception rồi trả empty

~~~typescript
try {
  return await store.readName(id);
} catch {
  return "";
}
~~~

Điều này che timeout, permission denied, serialization bug và lỗi lập trình. Chỉ chuyển exception thành kết quả khi đã phân loại và có hợp đồng rõ; không biến mọi lỗi thành một giá trị string.

### 12.6. Tạo Option nhưng vẫn cho some rỗng vô hạn

Option phân biệt có/không có; nó không bảo đảm value hợp lệ. Nếu domain cấm tên rỗng, dùng NonBlankName hoặc validate trước khi tạo some.

### 12.7. Đưa fallback vào repository

Repository trả "Khách hàng" khi không tìm thấy sẽ gắn persistence với ngôn ngữ giao diện. Caller cần biết not-found để chọn policy riêng.

### 12.8. Lặp defensive check dù type đã bảo đảm invariant

Nếu mọi caller nhận NonBlankName được tạo qua factory, việc lặp trim/empty checks ở mọi method có thể chỉ làm nhiễu. Nhưng dữ liệu từ network/database phải được parse qua boundary; đừng tin assertion kiểu.

### 12.9. Dùng null cho quá nhiều trạng thái

Null có thể biểu diễn absent, nhưng nếu còn cần not-found, forbidden, invalid và unavailable, một union rõ thường dễ hiểu hơn. Không ép một giá trị null mang nhiều ý nghĩa.

### 12.10. Thay kiểu trả về mà không migration

Đổi Promise<string> thành Promise<Option<string>> có thể phá consumer. Dùng API mới, wrapper compatibility, deprecation và kiểm tra consumer ngoài trước khi xóa API cũ.

## 13. Chỉ số và bằng chứng chẩn đoán

| Bằng chứng | Điều cần quan sát | Giới hạn |
| --- | --- | --- |
| Cùng một check empty lặp ở nhiều caller | Các caller có cùng giả định về empty không? | Một số caller có policy hiển thị khác nhau hợp lệ. |
| API trả "" cho not-found và null | Nhiều trạng thái bị gộp? | Có thể là contract legacy được giữ vì tương thích. |
| Fallback khác nhau ở từng caller | Caller đang tự đoán ý nghĩa? | Có thể là quyết định presentation có chủ đích. |
| Bug do bỏ quên empty check | API không bảo vệ/khai báo contract? | Có thể là lỗi caller đơn lẻ. |
| Catch exception rồi trả "" | Lỗi vận hành bị che? | Cần đọc loại exception và policy retry. |
| Nhiều phép trim/check cùng field | Validation bị phân tán? | Các boundary độc lập vẫn cần xác thực input. |
| API docs không mô tả empty | Consumer phải suy đoán? | Tài liệu thiếu không tự chứng minh implementation sai. |
| Consumer ép kiểu hoặc dùng || | Contract không khớp nhu cầu? | Cần kiểm tra semantics của giá trị 0/false/empty. |

Không có ngưỡng số caller để kết luận smell. Hãy đọc API, caller và test để chứng minh giá trị rỗng đang đại diện cho điều gì.

## 14. Quy trình refactoring

### Bước 1 — Tìm nguồn trả empty

Xác định method, nhánh và lý do trả chuỗi rỗng. Tách not-found, nullable field, invalid input và error.

### Bước 2 — Tìm mọi caller

Ghi cách mỗi caller xử lý empty: fallback, return, log, ghi đè hoặc nối chuỗi. Đừng sửa caller trước khi hiểu contract chung.

### Bước 3 — Xác nhận semantics với nghiệp vụ

Tên rỗng có hợp lệ không? Whitespace có được trim? Missing field khi PATCH là unchanged hay clear? Not-found có phải kết quả bình thường? Ai sở hữu fallback?

### Bước 4 — Chọn kiểu trả về diễn đạt đúng

- Chỉ found/not-found: Option/nullable.
- Nhiều kết quả có ý nghĩa: discriminated union.
- Có lỗi cần caller xử lý: Result hoặc lỗi theo convention rõ.
- Value bắt buộc có invariant: value object.
- Empty là dữ liệu hợp lệ: giữ string và diễn đạt update/absence riêng.

### Bước 5 — Đặt validation tại boundary

Parse dữ liệu bên ngoài, tạo value object ở nơi sở hữu invariant, không lặp cùng kiểm tra trong mọi tầng.

### Bước 6 — Viết contract tests

Test found, not-found, empty, whitespace, invalid ID, missing field, error và side effect. Test caller-specific fallback riêng ở presentation/use case.

### Bước 7 — Thêm API mới và adapter tương thích

Giữ API cũ tạm thời, chuyển consumer theo từng nhóm, theo dõi deprecation và tránh thay đổi nghĩa của payload hiện hữu.

### Bước 8 — Xóa quy ước sentinel cũ

Chỉ sau khi không còn consumer được hỗ trợ dựa vào chuỗi rỗng legacy. Kiểm tra SDK, plugin và client ngoài.

### Bước 9 — Quan sát sau triển khai

Theo dõi lỗi parse, not-found rate, exception, fallback và các request cập nhật bị clear nhầm. Chỉ số phải bảo vệ quyền riêng tư và không log nội dung nhạy cảm.

## 15. Bài tập tình huống

### Bài A — Tên khách hàng không tìm thấy

API trả chuỗi rỗng nếu không có row. Ba màn hình dùng ba fallback khác nhau.

**Hướng phân tích:** Dùng Option/nullable để biểu diễn not-found; mỗi presentation chọn fallback phù hợp. Lỗi store phải được giữ riêng.

### Bài B — Ghi chú được phép rỗng

Người dùng xóa ghi chú và server lưu chuỗi rỗng. Một refactor đổi mọi empty thành null.

**Hướng phân tích:** Đây có thể là thay đổi semantics sai. Giữ empty nếu đó là nội dung hợp lệ; biểu diễn unchanged/clear/set rõ trong API cập nhật.

### Bài C — Tên chỉ có whitespace

API trả chuỗi whitespace và caller kiểm tra empty chính xác, nên vẫn hiển thị tên trống.

**Hướng phân tích:** Xác định invariant nonblank và canonicalization. Kiểm tra ở boundary/factory, không yêu cầu mọi caller tự trim.

### Bài D — Database timeout bị đổi thành empty

Một service catch mọi exception rồi trả chuỗi rỗng. UI hiển thị "Chưa có tên".

**Hướng phân tích:** Lỗi vận hành bị che thành not-found. Phân loại unavailable và giữ đường retry/báo lỗi.

### Bài E — PATCH không có field

Request PATCH thiếu displayName nhưng server gán empty, làm xóa tên.

**Hướng phân tích:** Phân biệt unchanged với clear và set empty. Document semantics theo schema/media type và test từng payload.

### Bài F — Số 0 bị fallback

Một caller dùng suppliedValue || default, khiến số lượng 0 bị thay bằng mặc định.

**Hướng phân tích:** Dùng điều kiện theo contract, có thể là nullish check nếu chỉ null/undefined cần fallback. Không dùng falsy check chung.

### Bài G — Option chứa chuỗi rỗng

API trả some với empty string cho tên bắt buộc.

**Hướng phân tích:** Option chỉ biểu diễn presence. Dùng NonBlankName hoặc validate trước khi tạo some.

### Bài H — Hai consumer có policy khác nhau

Một caller muốn hiển thị fallback khi not-found; một caller khác muốn không gửi email.

**Hướng phân tích:** Cả hai có thể hợp lệ. API trả trạng thái rõ, consumer chọn hành động riêng; không đặt một fallback dùng chung trong repository.

### Bài I — API công khai dùng empty sentinel

Một SDK bên ngoài phụ thuộc getName(): string và coi empty là not-found.

**Hướng phân tích:** Giữ wrapper tương thích, thêm API mới rõ semantics, deprecate theo version. Không đổi return type âm thầm.

### Bài J — Dữ liệu cũ có empty

Database đã lưu empty string từ nhiều năm. Domain mới dùng NonBlankName.

**Hướng phân tích:** Cần kiểm kê dữ liệu và quyết định migration: chuyển thành null, giá trị chưa biết hay lỗi cần sửa. Không tự động map nếu sẽ mất ý nghĩa hoặc audit history.

## 16. Checklist review API

- API có mô tả empty string là dữ liệu hợp lệ hay sentinel không?
- Not-found có được phân biệt với empty value không?
- Missing field, null và empty có semantics cập nhật rõ không?
- Lỗi vận hành có bị chuyển thành empty không?
- Caller có phải lặp cùng một check phòng vệ không?
- Whitespace có được xử lý nhất quán tại boundary đúng không?
- Fallback có nằm ở presentation/application thay vì repository/domain không?
- Option có vô tình chứa giá trị vi phạm invariant không?
- Result/union có đủ phân biệt các trạng thái caller cần xử lý không?
- Có test found, not-found, empty, blank, malformed và failure không?
- API migration có giữ consumer legacy và versioning không?
- Việc refactor có tạo abstraction thừa hoặc bỏ validation ở boundary không?

Một nhận xét review có thể viết:

> **Dấu hiệu:** getDisplayName trả chuỗi rỗng cho cả row không tồn tại và displayName null; nhiều caller tự so sánh với chuỗi rỗng.  
> **Rủi ro:** caller xử lý not-found không nhất quán và có thể coi lỗi dữ liệu như không có tên.  
> **Đề xuất:** API mới trả Option<NonBlankName>; repository biểu diễn not-found rõ; presentation quyết định fallback. Giữ wrapper cũ trong thời gian deprecation.  
> **Kiểm chứng:** test found, not-found, blank, store failure và caller-specific fallback; xác minh PATCH không nhầm empty với missing.  
> **Tiêu chí:** caller không cần đoán sentinel, lỗi không bị che và empty hợp lệ ở các trường tùy chọn vẫn được giữ.

## Kết luận

Chuỗi rỗng là một giá trị string hợp lệ, nhưng **không tự nói lên vì sao nó rỗng**. Khi API dùng nó để gộp not-found, missing, invalid hoặc lỗi, caller phải lặp kiểm tra và tự diễn giải, tạo ra luồng xử lý thiếu nhất quán. Đó là dấu hiệu cần xem lại hợp đồng API.

Hãy phân biệt **empty, blank, absent, not-found và error**. Dùng Option khi chỉ cần presence, Result/union khi caller phải phân biệt nhiều kết quả, value object khi có invariant và sentinel có tên khi trạng thái đặc biệt thực sự thuộc hợp đồng. Đặt validation ở boundary có owner, để fallback ở tầng sở hữu trải nghiệm và migration API công khai có lộ trình.

**Mục tiêu không phải cấm chuỗi rỗng, mà là bảo đảm mỗi giá trị và trạng thái có nghĩa rõ, caller không phải đoán, và các kiểm tra phòng vệ chỉ xuất hiện ở nơi thực sự cần xác thực.**
## 4. Đặt câu hỏi về hợp đồng trước khi refactor

Trước khi thay kiểu trả về, hãy xác định API đang hứa điều gì và caller cần quyết định nào.

| Câu hỏi | Điều cần làm rõ |
| --- | --- |
| Empty string có phải dữ liệu hợp lệ? | Trường có cho phép người dùng xóa hoặc để trống không? |
| Not-found là kết quả bình thường? | Caller có thể hiển thị fallback hoặc tạo resource mới không? |
| Null có nghĩa gì? | Không có dữ liệu, chưa được tải, hay giá trị bị thiếu trong storage? |
| Lỗi được biểu diễn ra sao? | Exception, Result error hay trạng thái retry? |
| Whitespace có được chuẩn hóa? | Trim, giữ nguyên, hay từ chối? |
| Ai sở hữu fallback? | Domain, application hay presentation? |
| Caller nào cần trạng thái nào? | Có thể dùng một hợp đồng chung mà không làm mất thông tin không? |

### 4.1. Không dùng empty để che not-found

Nếu truy vấn không tìm thấy bản ghi, trả chuỗi rỗng làm mất sự khác biệt giữa **không có bản ghi** và **bản ghi có giá trị rỗng**. Một hàm tra cứu thường nên trả Option/nullable hoặc union. Caller quyết định cách hiển thị, còn repository/API chịu trách nhiệm nói đúng kết quả.

### 4.2. Không dùng empty để che lỗi

Một lỗi kết nối database không phải một tên khách hàng rỗng. Nếu API biến lỗi thành empty, caller có thể hiển thị fallback như thể không có dữ liệu, bỏ qua email cần gửi, ghi đè dữ liệu bằng empty hoặc coi request thành công dù thực tế thất bại. Lỗi phải được giữ đủ thông tin để tầng phù hợp quyết định retry, báo người dùng hoặc ghi log.

### 4.3. Không tự động biến empty thành exception

Nếu một trường tùy chọn được phép để trống, ném exception mỗi khi nhận empty cũng sai hợp đồng. Validation phải phản ánh quy tắc nghiệp vụ.

## 5. Thiết kế hợp đồng rõ bằng Option hoặc nullable

Nếu thao tác chỉ có hai kết quả: tìm thấy giá trị hoặc không tìm thấy, Option/nullable có thể đủ.

~~~typescript
type Option<T> =
  | { kind: "some"; value: T }
  | { kind: "none" };

interface CustomerDirectory {
  findDisplayName(id: string): Promise<Option<string>>;
}

class CustomerDirectoryAfter implements CustomerDirectory {
  constructor(private readonly store: CustomerStore) {}

  async findDisplayName(id: string): Promise<Option<string>> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return { kind: "none" };
    }

    return { kind: "some", value: row.displayName };
  }
}
~~~

Caller xử lý trạng thái rõ:

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectory,
  id: string
): Promise<void> {
  const result = await directory.findDisplayName(id);

  if (result.kind === "none") {
    render("Khách hàng");
    return;
  }

  render(result.value);
}
~~~

API không còn dùng chuỗi rỗng để đại diện not-found. Chuỗi rỗng nếu được phép vẫn có thể là value trong some; nếu tên không được phép rỗng, validation phải bảo đảm invariant trước khi tạo value.

### 5.1. Khi nullable là đủ

~~~typescript
function findLabel(key: string): string | null;
~~~

Đây có thể là lựa chọn gọn khi null được dành riêng cho not-found và lỗi được throw/reject. Phải bật strict null checks nhất quán và document contract. Đừng tạo Option tự chế nếu dự án đã có abstraction chuẩn.

### 5.2. Option không thay validation

Option chỉ nói có hoặc không có giá trị. Nó không bảo đảm string bên trong hợp lệ. Nếu some với chuỗi rỗng là không hợp lệ cho tên hiển thị, phải xác thực ở boundary hoặc dùng kiểu miền như NonBlankName.

## 6. Khi có nhiều kết quả, dùng Result hoặc discriminated union

~~~typescript
type CustomerLookup =
  | { kind: "found"; displayName: string }
  | { kind: "not-found" }
  | { kind: "invalid-id" };

type LookupError =
  | { kind: "invalid-id" }
  | { kind: "unavailable"; retryable: boolean };

type LookupResult =
  | { ok: true; value: { displayName: string } }
  | { ok: false; error: LookupError };
~~~

Đừng trả not-found cho database unavailable. Caller có thể hiển thị fallback khi không có hồ sơ, nhưng retry hoặc báo lỗi khi service unavailable.

### 6.1. Xử lý union tường minh

~~~typescript
function displayLookup(result: CustomerLookup): string {
  switch (result.kind) {
    case "found":
      return result.displayName;
    case "not-found":
      return "Khách hàng";
    case "invalid-id":
      return "Mã khách hàng không hợp lệ";
  }
}
~~~

Compiler có thể hỗ trợ phát hiện switch chưa xử lý khi union thay đổi, tùy cấu hình. Với switch quan trọng, dùng assertNever để kiểm tra exhaustive.

### 6.2. Không đưa mọi lỗi thành union khổng lồ

Nếu API có nhiều lỗi provider, không nhất thiết expose tất cả cho UI. Adapter có thể dịch lỗi kỹ thuật thành tập lỗi ứng dụng ổn định. Chỉ đưa ra những phân biệt mà caller cần quyết định.

## 7. Khi chuỗi rỗng là dữ liệu hợp lệ

Một trường ghi chú có thể cho phép empty string. Khi người dùng xóa ghi chú, empty có thể biểu diễn nội dung mới. Nếu API đổi empty thành None, nó có thể biến thao tác xóa thành “không cập nhật”.

~~~typescript
type FieldUpdate<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };
~~~

- unchanged: giữ nội dung cũ;
- set: đặt nội dung mới, có thể là chuỗi rỗng nếu domain cho phép;
- clear: xóa theo ngữ nghĩa miền.

Trong PATCH, field không xuất hiện thường có nghĩa không thay đổi; field xuất hiện với empty là giá trị được gửi; field null có thể mang nghĩa clear theo schema. Semantics phụ thuộc media type/API contract. Hãy test payload thiếu field, null, empty, whitespace và giá trị bình thường.

## 8. Sentinel có chủ đích khác empty ngầm

~~~typescript
type SearchLabel =
  | { kind: "available"; text: string }
  | { kind: "not-configured" };
~~~

Sentinel tốt có ý nghĩa đơn nhất, được đặt tên, không nhầm với dữ liệu hợp lệ, có test và không che exception. Một chuỗi đặc biệt như "N/A" vẫn có nguy cơ collision với dữ liệu thật.

Nếu hàm trả "Khách hàng" khi không tìm thấy, nó đã chọn presentation policy. Điều đó có thể phù hợp với API dành riêng cho UI, nhưng không phù hợp nếu domain lookup cần phân biệt found/not-found. Đặt fallback ở tầng sở hữu quyết định đó.

## 9. Tập trung validation tại boundary có ý nghĩa

~~~mermaid
flowchart TD
  RAW["HTTP / JSON / Database / User Input"] --> PARSE["Parse và validate boundary"]
  PARSE --> DOMAIN["Giá trị miền hợp lệ"]
  DOMAIN --> USE["Use case"]
  USE --> VIEW["Presentation chọn fallback"]
  USE --> PORT["Port / adapter xử lý I/O"]
~~~

- Input boundary: kiểm tra kiểu, định dạng, giới hạn và required fields.
- Domain boundary: bảo vệ invariant của value object/entity.
- Use case: điều phối và xử lý kết quả theo contract.
- Presentation: chọn fallback/label theo trải nghiệm.
- Adapter: dịch lỗi và kiểu dữ liệu của hệ thống ngoài.

### 9.1. Value object cho tên không rỗng

~~~typescript
class NonBlankName {
  private constructor(readonly value: string) {}

  static create(input: unknown): NonBlankName {
    if (
      typeof input !== "string" ||
      input.trim().length === 0
    ) {
      throw new Error("INVALID_DISPLAY_NAME");
    }

    return new NonBlankName(input.trim());
  }
}
~~~

Sau khi tạo thành công, caller có thể tin rằng NonBlankName không rỗng theo invariant này. Nếu cần giữ whitespace gốc, factory cần giữ raw value và kiểm tra canonical form riêng.

### 9.2. Đừng kiểm tra lại invariant đã được bảo đảm mà không có lý do

Nếu function chỉ nhận NonBlankName, lặp kiểm tra trim ở mọi method có thể là defensive programming dư thừa. Khi dữ liệu được deserialize hoặc cast từ ngoài, phải tạo lại value object qua factory; kiểu tĩnh không xác thực dữ liệu runtime.

## 10. Refactoring API cũ mà giữ tương thích

Đổi thẳng getDisplayName từ Promise<string> thành Promise<Option<string>> có thể làm consumer không biên dịch. Cần migration có lộ trình.

~~~typescript
interface CustomerDirectoryV2 {
  findDisplayName(id: string): Promise<Option<NonBlankName>>;
}

class CustomerDirectoryCompat {
  constructor(private readonly v2: CustomerDirectoryV2) {}

  async getDisplayName(id: string): Promise<string> {
    const result = await this.v2.findDisplayName(id);
    if (result.kind === "none") return "";
    return result.value.value;
  }
}
~~~

Wrapper giữ hành vi cũ cho consumer cũ. Đây là compatibility adapter có thời hạn; cần deprecation notice và ngày loại bỏ rõ. Consumer mới nên dùng API có semantics rõ.

Caller cần fallback có thể hiển thị label; caller gửi email có thể bỏ qua not-found hoặc trả lỗi nghiệp vụ; caller audit có thể ghi nhận không tìm thấy. Cùng một kết quả lookup nhưng policy consumer khác nhau, vì vậy API cần truyền trạng thái rõ thay vì chọn hành động thay mọi caller.

Chỉ loại API cũ sau khi kiểm tra consumer nội bộ, SDK, plugin và integration ngoài. Nếu API public, dùng versioning/deprecation theo chính sách phát hành.

## 4. Đặt câu hỏi về hợp đồng trước khi refactor

Trước khi thay kiểu trả về, hãy xác định API đang hứa điều gì và caller cần quyết định nào.

| Câu hỏi | Điều cần làm rõ |
| --- | --- |
| Empty string có phải dữ liệu hợp lệ? | Trường có cho phép người dùng xóa hoặc để trống không? |
| Not-found là kết quả bình thường? | Caller có thể hiển thị fallback hoặc tạo resource mới không? |
| Null có nghĩa gì? | Không có dữ liệu, chưa được tải, hay giá trị bị thiếu trong storage? |
| Lỗi được biểu diễn ra sao? | Exception, Result error hay trạng thái retry? |
| Whitespace có được chuẩn hóa? | Trim, giữ nguyên, hay từ chối? |
| Ai sở hữu fallback? | Domain, application hay presentation? |
| Caller nào cần trạng thái nào? | Có thể dùng một hợp đồng chung mà không làm mất thông tin không? |

### 4.1. Không dùng empty để che not-found

Nếu truy vấn không tìm thấy bản ghi, trả chuỗi rỗng làm mất sự khác biệt giữa **không có bản ghi** và **bản ghi có giá trị rỗng**.

Một hàm tra cứu thường nên trả Option/nullable hoặc union. Caller quyết định cách hiển thị, còn repository/API chịu trách nhiệm nói đúng kết quả.

### 4.2. Không dùng empty để che lỗi

Một lỗi kết nối database không phải một tên khách hàng rỗng. Nếu API biến lỗi thành empty, caller có thể:

- hiển thị fallback như thể không có dữ liệu;
- bỏ qua một email cần gửi;
- ghi đè dữ liệu hiện có bằng empty;
- bỏ qua cảnh báo vận hành;
- coi request thành công dù thực tế thất bại.

Lỗi phải được giữ đủ thông tin để tầng phù hợp quyết định retry, báo người dùng hoặc ghi log.

### 4.3. Không tự động biến empty thành exception

Nếu một trường tùy chọn được phép để trống, ném exception mỗi khi nhận empty cũng sai hợp đồng. Validation phải phản ánh quy tắc nghiệp vụ, không phản ánh sở thích của người thiết kế API.

## 5. Thiết kế hợp đồng rõ bằng Option hoặc nullable

Nếu thao tác chỉ có hai kết quả có ý nghĩa: **tìm thấy giá trị** hoặc **không tìm thấy**, Option/nullable có thể đủ.

~~~typescript
type Option<T> =
  | { kind: "some"; value: T }
  | { kind: "none" };

interface CustomerDirectory {
  findDisplayName(id: string): Promise<Option<string>>;
}
~~~

Implementation:

~~~typescript
class CustomerDirectoryAfter implements CustomerDirectory {
  constructor(private readonly store: CustomerStore) {}

  async findDisplayName(id: string): Promise<Option<string>> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return { kind: "none" };
    }

    return {
      kind: "some",
      value: row.displayName
    };
  }
}
~~~

Caller phải xử lý rõ trạng thái:

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectory,
  id: string
): Promise<void> {
  const result = await directory.findDisplayName(id);

  if (result.kind === "none") {
    render("Khách hàng");
    return;
  }

  render(result.value);
}
~~~

API không còn dùng chuỗi rỗng để đại diện not-found. Chuỗi rỗng nếu được phép vẫn có thể là một value trong some; nếu tên không được phép rỗng, validation cần bảo đảm invariant trước khi tạo value.

### 5.1. Khi nullable là đủ

Trong TypeScript, chữ ký sau có thể diễn đạt hai trạng thái:

~~~typescript
function findLabel(key: string): string | null;
~~~

Đây có thể là lựa chọn gọn khi null được dành riêng cho not-found và lỗi được throw/reject. Nhưng phải bật và sử dụng strict null checks nhất quán, đồng thời document contract.

Option union có thể dễ mở rộng và làm rõ ý nghĩa hơn trong codebase có convention riêng. Đừng tạo Option tự chế nếu dự án đã dùng một abstraction chuẩn.

### 5.2. Option không thay validation

Option chỉ nói **có hoặc không có giá trị**. Nó không bảo đảm string bên trong hợp lệ. Nếu some("") là không hợp lệ cho tên hiển thị, phải xác thực ở boundary hoặc dùng một kiểu miền như NonBlankName.

## 6. Khi có nhiều kết quả, dùng Result hoặc discriminated union

Nếu caller cần phân biệt not-found, invalid input và lỗi vận hành, một union rõ có thể phù hợp:

~~~typescript
type CustomerLookup =
  | { kind: "found"; displayName: string }
  | { kind: "not-found" }
  | { kind: "invalid-id" };
~~~

Nếu database có thể timeout, có thể thêm trạng thái lỗi hoặc biểu diễn lỗi qua Promise rejection theo convention ứng dụng:

~~~typescript
type LookupError =
  | { kind: "invalid-id" }
  | { kind: "unavailable"; retryable: boolean };

type LookupResult =
  | { ok: true; value: { displayName: string } }
  | { ok: false; error: LookupError };
~~~

Đừng trả not-found cho database unavailable. Caller có thể xử lý hai trạng thái khác nhau: fallback khi không có hồ sơ, retry hoặc báo lỗi khi service unavailable.

### 6.1. Ví dụ caller exhaustive

~~~typescript
function displayLookup(result: CustomerLookup): string {
  switch (result.kind) {
    case "found":
      return result.displayName;
    case "not-found":
      return "Khách hàng";
    case "invalid-id":
      return "Mã khách hàng không hợp lệ";
  }
}
~~~

Nếu thêm một trạng thái vào union, compiler có thể hỗ trợ phát hiện các switch chưa xử lý, tùy cấu hình và cách viết. Với switch quan trọng, có thể dùng assertNever để buộc exhaustive handling.

### 6.2. Đừng đưa mọi lỗi thành union khổng lồ

Nếu một API có hàng chục loại lỗi provider, không nhất thiết expose tất cả chi tiết đó cho UI. Adapter có thể dịch lỗi kỹ thuật thành một tập lỗi ứng dụng ổn định. Hãy chỉ đưa ra những phân biệt mà caller thực sự cần quyết định.

## 7. Khi chuỗi rỗng là dữ liệu hợp lệ

Một trường **ghi chú** có thể cho phép empty string. Khi người dùng xóa ghi chú, empty có thể biểu diễn nội dung mới sau chỉnh sửa. Nếu API đổi empty thành None, nó có thể biến thao tác xóa thành “không cập nhật”.

Ví dụ hợp đồng cập nhật:

~~~typescript
type FieldUpdate<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };
~~~

Với trường note:

~~~typescript
type NoteUpdate = FieldUpdate<string>;
~~~

Ba trạng thái được diễn đạt tường minh:

- unchanged: giữ nội dung cũ;
- set: đặt nội dung mới, có thể là chuỗi rỗng nếu domain cho phép;
- clear: xóa theo ngữ nghĩa miền, ví dụ đặt null hoặc bỏ liên kết.

Có thể chuỗi rỗng và clear cùng có nghĩa xóa trong một API cụ thể, nhưng phải quy định rõ. Không nên để caller đoán từ payload.

### 7.1. HTTP PATCH và cập nhật một phần

Trong một request PATCH, field không xuất hiện thường có nghĩa không thay đổi; field xuất hiện với chuỗi rỗng là giá trị được gửi; field null có thể mang nghĩa clear theo schema. Semantics chính xác phụ thuộc media type/API contract.

Không được tự động coi mọi PATCH JSON đều tuân theo cùng một quy tắc. Hãy document và test các payload: thiếu field, null, empty, whitespace và giá trị bình thường.

## 8. Sentinel có chủ đích khác empty string ngầm

Một sentinel có thể hợp lệ nếu nó được định nghĩa rõ và caller có cách xử lý an toàn. Ví dụ một enum:

~~~typescript
type SearchLabel =
  | { kind: "available"; text: string }
  | { kind: "not-configured" };
~~~

Cách này rõ hơn việc dùng chuỗi " " hoặc "" làm tín hiệu ngầm. Nếu sentinel là một giá trị string đặc biệt như "N/A", có nguy cơ đụng dữ liệu thực và vẫn cần document.

**Sentinel tốt** có những thuộc tính:

- ý nghĩa đơn nhất, được đặt tên;
- không thể nhầm với dữ liệu hợp lệ hoặc có collision được xử lý;
- caller được hướng dẫn xử lý;
- có test cho mọi nhánh;
- không che exception hay trạng thái vận hành.

### 8.1. Default value không phải lúc nào cũng là sentinel

Nếu hàm trả "Khách hàng" khi không tìm thấy, nó đã chọn một presentation policy. Điều đó có thể phù hợp nếu API được thiết kế riêng để trả label hiển thị; nhưng không phù hợp nếu domain lookup cần phân biệt found/not-found.

Đặt fallback tại tầng thực sự sở hữu quyết định đó. Không đưa nhãn UI vào repository chỉ để tránh caller kiểm tra.

## 9. Tập trung validation tại boundary có ý nghĩa

Một API tốt không buộc mọi caller xác thực lại cùng một invariant. Nhưng cũng không nên bỏ kiểm tra ở ranh giới nhận dữ liệu không tin cậy.

~~~mermaid
flowchart TD
  RAW["HTTP / JSON / Database / User Input"] --> PARSE["Parse và validate boundary"]
  PARSE --> DOMAIN["Giá trị miền hợp lệ"]
  DOMAIN --> USE["Use case"]
  USE --> VIEW["Presentation chọn fallback"]
  USE --> PORT["Port / adapter xử lý I/O"]
~~~

- **Input boundary:** kiểm tra kiểu, định dạng, giới hạn và required fields.
- **Domain boundary:** bảo vệ invariant của value object/entity.
- **Use case:** điều phối và xử lý kết quả theo contract.
- **Presentation:** chọn fallback/label theo trải nghiệm.
- **Adapter:** dịch lỗi và kiểu dữ liệu của hệ thống ngoài.

### 9.1. Value object cho tên không rỗng

~~~typescript
class NonBlankName {
  private constructor(readonly value: string) {}

  static create(input: unknown): NonBlankName {
    if (
      typeof input !== "string" ||
      input.trim().length === 0
    ) {
      throw new Error("INVALID_DISPLAY_NAME");
    }

    return new NonBlankName(input.trim());
  }
}
~~~

Sau khi tạo thành công, caller có thể tin rằng NonBlankName không rỗng theo invariant này. Nó không phải string tùy ý. Nếu cần giữ nguyên whitespace người dùng nhập, factory cần giữ raw value và kiểm tra canonical form riêng.

### 9.2. Đừng kiểm tra lại invariant đã được bảo đảm mà không có lý do

Nếu một function chỉ nhận NonBlankName, lặp kiểm tra trim ở mọi method có thể là defensive programming dư thừa. Tuy nhiên, khi dữ liệu được deserialize hoặc cast từ bên ngoài, phải tạo lại value object qua factory; kiểu tĩnh không xác thực dữ liệu runtime.

### 9.3. Kiểm tra theo boundary, không theo số tầng

Không cần kiểm tra chuỗi ở controller, service, domain, repository và presenter nếu mỗi tầng đều nhận cùng một kiểu đã được xác thực. Nhưng mỗi boundary độc lập nhận dữ liệu không tin cậy cần kiểm tra contract của chính nó.

Mục tiêu là **một invariant có owner và điểm xác thực rõ**, không phải xóa mọi validation.

## 10. Refactoring API cũ mà giữ tương thích

Nếu getDisplayName(id): Promise<string> đã được consumer sử dụng, đổi thẳng thành Promise<Option<string>> có thể làm tất cả caller không biên dịch. Cần migration có lộ trình.

### 10.1. Thêm API mới có ngữ nghĩa rõ

~~~typescript
interface CustomerDirectoryV2 {
  findDisplayName(id: string): Promise<Option<NonBlankName>>;
}
~~~

Tên method thể hiện đây là lookup; kiểu trả về phân biệt không tìm thấy. NonBlankName thể hiện invariant tên đã xác thực.

### 10.2. Giữ wrapper cũ trong giai đoạn chuyển đổi

~~~typescript
class CustomerDirectoryCompat {
  constructor(private readonly v2: CustomerDirectoryV2) {}

  async getDisplayName(id: string): Promise<string> {
    const result = await this.v2.findDisplayName(id);

    if (result.kind === "none") {
      return "";
    }

    return result.value.value;
  }
}
~~~

Wrapper này giữ hành vi cũ cho consumer cũ. Nó là một compatibility adapter có thời hạn; cần deprecation notice và ngày loại bỏ rõ. Không để consumer mới tiếp tục phụ thuộc sentinel cũ.

### 10.3. Di chuyển caller theo nhu cầu

Caller cần fallback có thể xử lý none để hiển thị label. Caller gửi email có thể bỏ qua not-found hoặc trả lỗi nghiệp vụ theo contract. Caller audit có thể ghi nhận không tìm thấy. Cùng một kết quả lookup nhưng policy của consumer khác nhau; đó là lý do API cần truyền trạng thái rõ, không chọn hành động thay mọi caller.

### 10.4. Xóa wrapper khi không còn consumer

Chỉ loại API cũ sau khi kiểm tra consumer nội bộ, SDK, plugin và integration ngoài. Search trong repository không chứng minh không có consumer bên ngoài. Nếu API public, dùng versioning/deprecation theo chính sách phát hành.


