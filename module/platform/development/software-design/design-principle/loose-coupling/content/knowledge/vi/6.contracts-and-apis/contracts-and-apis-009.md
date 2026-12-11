# Ghi rõ quy tắc null, giá trị mặc định và dữ liệu không hợp lệ

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Hợp đồng và API**. Module hướng dẫn thiết kế thành phần liên kết lỏng để giảm tác động dây chuyền khi thay đổi triển khai, đồng thời giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt và vận dụng encapsulation, Dependency Inversion, dependency injection cùng kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào ba quy tắc dữ liệu cần được công bố rõ trong mọi hợp đồng cộng tác: cách hiểu giá trị `null`, cách áp dụng giá trị mặc định và cách xử lý dữ liệu không hợp lệ.

## 1. Vì sao hợp đồng phải nói rõ các trường hợp biên?

Một API có thể mô tả tên trường và kiểu dữ liệu nhưng vẫn để lại nhiều cách hiểu khác nhau. Với trường `phone`, một client có thể bỏ trường khi chưa biết số điện thoại; client khác gửi `null` để thể hiện người dùng đã xóa số; server lại tự điền số mặc định. Cả ba bên đều có thể gửi và nhận JSON hợp lệ về cú pháp, nhưng không thống nhất ý nghĩa nghiệp vụ.

Sự mơ hồ thường dẫn đến lỗi khó phát hiện:

- Một giá trị bị mất vì server hiểu `null` là “không cập nhật”, trong khi client muốn xóa dữ liệu.
- Một giá trị mặc định được áp dụng khác nhau ở client và server, khiến hai bên hiển thị hoặc tính toán kết quả khác nhau.
- Dữ liệu sai được âm thầm thay bằng giá trị mặc định, làm lỗi đầu vào biến thành sai lệch nghiệp vụ.
- Consumer từ chối trường mới dù trường đó được thêm với mục đích tương thích.
- Một API trả lỗi chung chung, khiến client không biết nên sửa dữ liệu, xác thực lại hay thử lại.

Hợp đồng rõ ràng cần xác định không chỉ kiểu dữ liệu hợp lệ mà còn cách diễn giải trường bị thiếu, `null`, giá trị mặc định, giá trị không biết và dữ liệu vi phạm quy tắc. Những quy tắc này giúp producer và consumer phát triển độc lập mà vẫn hiểu cùng một hành vi.

## 2. Phân biệt trường bị thiếu, `null` và giá trị cụ thể

Trong JSON, ba trạng thái sau khác nhau:

```json
{}
```

```json
{ "middleName": null }
```

```json
{ "middleName": "Minh" }
```

- **Bị thiếu (absent):** thông điệp không có thuộc tính `middleName`. Hợp đồng có thể hiểu là chưa cung cấp thông tin, dùng giá trị mặc định, giữ nguyên giá trị hiện tại hoặc không áp dụng trường này.
- **`null`:** thuộc tính có mặt và có giá trị rỗng được biểu diễn tường minh. Nó có thể có nghĩa là không có giá trị, đã xóa giá trị hoặc không áp dụng; hợp đồng phải chọn và công bố ý nghĩa.
- **Giá trị cụ thể:** bên gửi cung cấp một giá trị mà consumer cần kiểm tra theo kiểu, miền giá trị và quy tắc nghiệp vụ.

Không nên tự suy ra `null` và absent có cùng ý nghĩa. Với một số API, hai trạng thái được cố ý xem như nhau; với API khác, chúng mang ý nghĩa khác nhau. Điều quan trọng là mọi phía dùng cùng một quy tắc.

### 2.1. Thể hiện ba trạng thái trong kiểu dữ liệu

Trong TypeScript, khai báo sau cho phép thuộc tính vắng mặt hoặc chứa chuỗi, nhưng không cho phép `null`:

```ts
type ProfileInput = {
  middleName?: string;
};
```

Nếu hợp đồng cần chấp nhận cả ba trạng thái, kiểu có thể được viết:

```ts
type ProfileInput = {
  middleName?: string | null;
};
```

Ý nghĩa của kiểu này là:

- `{}`: không cung cấp `middleName`.
- `{ middleName: null }`: cung cấp `null` tường minh.
- `{ middleName: "Minh" }`: cung cấp chuỗi.

Kiểu dữ liệu chỉ giúp biểu diễn các trạng thái. Nó chưa quyết định ứng dụng sẽ làm gì với từng trạng thái. Hợp đồng cần mô tả hành vi tương ứng.

### 2.2. `null` không phải chuỗi rỗng hoặc giá trị mặc định

Các giá trị `null`, `""`, `0`, `false` và thuộc tính bị thiếu không thể thay thế tùy tiện cho nhau:

| Giá trị | Ý nghĩa thường gặp | Câu hỏi cần ghi rõ |
| --- | --- | --- |
| Thuộc tính bị thiếu | Không cung cấp | Có dùng mặc định, giữ nguyên hay từ chối? |
| `null` | Không có giá trị tường minh | Có nghĩa xóa, không biết hay không áp dụng? |
| `""` | Chuỗi có độ dài bằng 0 | Chuỗi rỗng có hợp lệ không? Có được chuẩn hóa thành thiếu không? |
| `0` | Số không | Số không có phải giá trị nghiệp vụ hợp lệ không? |
| `false` | Giá trị boolean sai | Có phải người dùng đã chọn tắt không? |

Ví dụ, `discountRate: 0` thường có nghĩa là không giảm giá. Nếu code dùng phép kiểm tra truthy như `if (!input.discountRate)`, số 0 có thể bị hiểu nhầm là thiếu và bị thay bằng mức mặc định. Nên kiểm tra sự hiện diện của thuộc tính hoặc so sánh với `undefined` theo đúng mô hình dữ liệu.

## 3. Quy định ý nghĩa của `null` theo ngữ cảnh

`null` không có một ý nghĩa nghiệp vụ chung cho mọi trường. Hợp đồng cần ghi rõ ý nghĩa theo từng thuộc tính và theo từng thao tác.

Các cách diễn giải thường gặp:

1. **Không có giá trị:** trường có thể chưa được biết hoặc chưa có dữ liệu, ví dụ `middleName: null`.
2. **Không áp dụng:** trường không liên quan đến loại đối tượng này, ví dụ `companyRegistrationNumber: null` đối với khách hàng cá nhân.
3. **Xóa giá trị hiện tại:** trong một thao tác cập nhật, `null` yêu cầu xóa số điện thoại hoặc địa chỉ phụ.
4. **Giá trị chưa được xác định:** dữ liệu sẽ được tính hoặc nhận sau, chẳng hạn `deliveryDate: null` khi chưa có lịch giao.
5. **Không được phép:** trường bắt buộc không chấp nhận `null`; gửi `null` phải trả lỗi validation.

Không nên dùng cùng một cách diễn giải cho mọi endpoint chỉ vì các trường có cùng kiểu. Ví dụ, `null` trong phản hồi có thể biểu thị dữ liệu chưa có, trong khi `null` trong yêu cầu cập nhật có thể biểu thị yêu cầu xóa.

### 3.1. Ví dụ hợp đồng hồ sơ khách hàng

Giả sử hồ sơ khách hàng có `middleName` và `phoneNumber`:

| Trường hợp | Quy tắc hợp đồng ví dụ |
| --- | --- |
| `middleName` bị thiếu khi tạo hồ sơ | Lưu là chưa có tên đệm |
| `middleName: null` khi tạo hồ sơ | Chấp nhận và lưu là chưa có tên đệm |
| `middleName: ""` | Từ chối vì tên đệm không được là chuỗi rỗng |
| `phoneNumber` bị thiếu khi cập nhật một phần | Giữ nguyên số điện thoại hiện tại |
| `phoneNumber: null` khi cập nhật một phần | Xóa số điện thoại nếu nghiệp vụ cho phép |
| `phoneNumber: "abc"` | Từ chối vì không đúng định dạng |

Quy tắc này phải được phản ánh nhất quán trong tài liệu API, validator, logic cập nhật và kiểm thử. Nếu client không thể biết `null` có xóa dữ liệu hay không, nó không thể sử dụng API một cách an toàn.

## 4. Quy tắc absent và `null` trong thao tác cập nhật

Một trong những nơi cần phân biệt rõ nhất là API cập nhật. Với một yêu cầu cập nhật một phần, cách hiểu thường gặp là:

- Thuộc tính bị thiếu: không thay đổi giá trị hiện tại.
- Thuộc tính có giá trị: cập nhật sang giá trị mới.
- Thuộc tính là `null`: xóa giá trị nếu trường cho phép xóa.

Ví dụ:

```json
{
  "displayName": "Lan"
}
```

Chỉ cập nhật tên hiển thị; các trường khác được giữ nguyên.

```json
{
  "displayName": null
}
```

Yêu cầu xóa tên hiển thị, nếu hợp đồng cho phép thao tác này. Nếu `displayName` là trường bắt buộc, server phải từ chối thay vì âm thầm đặt thành chuỗi rỗng.

Đây là quy tắc thường gặp với PATCH, nhưng không thể giả định mọi endpoint PATCH đều dùng cùng semantics. JSON Merge Patch (RFC 7396), chẳng hạn, dùng `null` để biểu thị xóa một thành viên trong đối tượng đích. API dùng JSON Patch (RFC 6902) biểu diễn thao tác xóa bằng operation `remove`, tách biệt với việc đặt giá trị thành `null`. Hãy công bố media type và semantics mà API thực sự hỗ trợ.

### 4.1. Ví dụ xử lý cập nhật trong code

```ts
type UpdateProfileInput = {
  displayName?: string | null;
};

function applyProfileUpdate(
  profile: Profile,
  input: UpdateProfileInput,
): Profile {
  if (Object.hasOwn(input, "displayName")) {
    if (input.displayName === null) {
      return profile.withDisplayName(null);
    }

    if (typeof input.displayName === "string") {
      return profile.withDisplayName(input.displayName);
    }
  }

  return profile;
}
```

Trong ví dụ này, `Object.hasOwn` kiểm tra thuộc tính có được gửi hay không. Chỉ kiểm tra `input.displayName !== undefined` có thể không đủ nếu mô hình hoặc bộ giải mã đã biến mất sự khác biệt giữa absent và giá trị `undefined`. JSON không có kiểu `undefined`, nhưng các object JavaScript có thể có thuộc tính với giá trị `undefined`; cần quy định cách serializer và parser xử lý trường hợp đó.

Với cập nhật toàn bộ tài nguyên (thường qua PUT), hợp đồng có thể yêu cầu mọi trường bắt buộc phải xuất hiện và diễn giải giá trị thiếu khác với PATCH. Không nên dùng cùng validator cho cả hai kiểu thao tác nếu semantics khác nhau.

## 5. Ghi rõ giá trị mặc định

Giá trị mặc định (default) là giá trị được dùng khi bên gửi không cung cấp một trường theo quy tắc đã công bố. Default có thể thuộc hợp đồng API, ứng dụng, domain hoặc cơ sở dữ liệu. Các lớp này cần thống nhất về mục đích và thời điểm áp dụng.

Ví dụ, API tạo đơn hàng có trường `currency` tùy chọn. Nếu không cung cấp, hệ thống có thể dùng tiền tệ mặc định theo cửa hàng. Hợp đồng cần ghi:

- Default là giá trị nào hoặc được xác định từ nguồn nào.
- Default được áp dụng khi trường absent hay cả khi trường là `null`.
- Giá trị không hợp lệ có bị thay bằng default không (thông thường nên từ chối).
- Default được xác định tại thời điểm nào và có phụ thuộc cấu hình người dùng/cửa hàng không.
- Giá trị thực tế sau khi áp dụng default có được trả về trong response không.
- Default có ổn định giữa các phiên bản và môi trường hay có thể thay đổi.

Ví dụ quy tắc:

| Đầu vào `currency` | Hành vi |
| --- | --- |
| Bị thiếu | Dùng tiền tệ mặc định của cửa hàng tại thời điểm tạo đơn |
| `null` | Từ chối vì trường có mặt nhưng không có giá trị |
| `"VND"` | Chấp nhận nếu cửa hàng hỗ trợ VND |
| `"XYZ"` | Từ chối nếu không phải mã tiền tệ được hỗ trợ |

Việc phân biệt absent và `null` giúp client chủ động hơn. Nếu muốn `null` cũng có nghĩa “dùng mặc định”, cần nói rõ và kiểm thử quy tắc đó.

### 5.1. Default phải được áp dụng ở một nơi có thẩm quyền

Nếu client tự áp dụng default `currency = "VND"` còn server lấy tiền tệ theo cấu hình cửa hàng, hai bên có thể không đồng ý về giá trị thực tế. Nên xác định một nơi có thẩm quyền áp dụng default. Với quy tắc nghiệp vụ, nơi đó thường là server hoặc domain service sở hữu nghiệp vụ.

Response nên trả lại giá trị đã được chấp nhận và áp dụng:

```json
{
  "orderId": "ord-2048",
  "currency": "VND",
  "currencySource": "store-default"
}
```

Trường `currencySource` là tùy chọn tùy nhu cầu sản phẩm; điểm quan trọng là client có thể biết giá trị thực tế đang được dùng. Không nên yêu cầu client tự đoán default từ cấu hình không thuộc quyền sở hữu của nó.

### 5.2. Phân biệt default với fallback khi lỗi

Default được áp dụng khi dữ liệu không được cung cấp theo hợp đồng. Fallback là hành vi thay thế khi một thao tác hoặc nguồn dữ liệu không hoạt động. Hai khái niệm khác nhau.

Ví dụ, nếu client không gửi `locale`, server có thể dùng locale mặc định của tài khoản. Đó là default. Nếu dịch vụ dịch thuật bị lỗi và hệ thống chuyển sang tiếng Anh, đó là fallback. Fallback có thể che giấu sự cố nếu không được quan sát hoặc thông báo.

Không nên biến dữ liệu sai thành default một cách âm thầm. Nếu `quantity` là `-5`, thay nó bằng `1` sẽ tạo đơn hàng khác với yêu cầu của người dùng và làm mất dấu lỗi đầu vào. Nên từ chối với lỗi có thể xử lý, trừ khi nghiệp vụ đã định nghĩa rõ một quy tắc hiệu chỉnh.

## 6. Default trong schema không tự động có nghĩa là server đã áp dụng

Một số định dạng schema cho phép mô tả giá trị mặc định. Ví dụ JSON Schema có keyword `default` như một annotation để cung cấp thông tin cho công cụ hoặc người đọc. Bản thân keyword này không bắt buộc mọi validator phải sửa payload và điền giá trị đó.

Ví dụ:

```json
{
  "type": "object",
  "properties": {
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 20
    }
  }
}
```

Schema trên mô tả `pageSize` là số nguyên trong khoảng cho phép và công bố default gợi ý là `20`. Hệ thống vẫn cần quy định rõ ứng dụng nào điền default và ở thời điểm nào. Một validator có thể chỉ xác nhận giá trị nếu có, mà không biến `{}` thành `{ "pageSize": 20 }`.

Nếu dùng OpenAPI hoặc JSON Schema, hãy phân biệt:

- Trường có bắt buộc xuất hiện hay không (`required`).
- Trường có chấp nhận `null` hay không (nullable/type union theo phiên bản schema).
- Trường có miền giá trị nào (minimum, maximum, enum, pattern, length...).
- Default được công bố để tham khảo hay được ứng dụng thực sự áp dụng.
- Validator chỉ kiểm tra hay còn chuẩn hóa/thay đổi dữ liệu.

Không nên dựa vào một thuộc tính `default` trong tài liệu để giả định mọi client, gateway và server sẽ có cùng hành vi.

## 7. Dữ liệu không hợp lệ là gì?

Dữ liệu không hợp lệ (invalid data) là dữ liệu không đáp ứng hợp đồng cú pháp, kiểu, miền giá trị hoặc quy tắc nghiệp vụ. Có thể phân biệt một số lớp kiểm tra:

1. **Lỗi cú pháp/parse:** JSON sai cấu trúc, encoding không hợp lệ hoặc payload không thể giải mã.
2. **Lỗi cấu trúc/schema:** thiếu trường bắt buộc, sai kiểu, sai định dạng, có trường không được phép hoặc cấu trúc lồng nhau không đúng.
3. **Lỗi miền giá trị:** số lượng âm, chuỗi quá dài, ngày ngoài phạm vi, mã không thuộc tập được hỗ trợ.
4. **Lỗi quy tắc nghiệp vụ:** ngày kết thúc trước ngày bắt đầu, tài khoản không thể chuyển trạng thái hoặc tổng tiền không khớp quy tắc.
5. **Lỗi ngữ cảnh/quyền:** dữ liệu có thể hợp lệ về hình dạng nhưng không được phép áp dụng cho người dùng, tài nguyên hoặc trạng thái hiện tại.

Phân loại giúp chọn cách phản hồi phù hợp. Lỗi parse hoặc schema thường được phát hiện ở biên giao tiếp. Quy tắc nghiệp vụ nên được xác minh ở module sở hữu bất biến, vì chỉ module đó mới có đủ ngữ cảnh để đánh giá tính đúng đắn.

## 8. Validation tại ranh giới và trong domain

Validation nên diễn ra ở nơi dữ liệu đi vào hệ thống, trước khi dữ liệu không đáng tin cậy được dùng để thay đổi trạng thái. Tuy nhiên, không nên đặt mọi quy tắc vào một validator tổng quát rồi để domain giả định dữ liệu luôn đúng.

Một luồng xử lý thường có các bước:

```mermaid
flowchart TD
    A[Request / message arrives] --> B[Parse and decode]
    B --> C[Validate schema and field constraints]
    C --> D[Normalize permitted representations]
    D --> E[Apply documented defaults]
    E --> F[Check domain invariants]
    F --> G[Execute use case]
    C -->|invalid| H[Return structured validation error]
    F -->|rule violation| I[Return domain error]
```

Ở ranh giới, adapter có thể kiểm tra payload có đúng kiểu, trường bắt buộc, độ dài, định dạng và giới hạn kích thước không. Sau đó, dữ liệu được chuyển thành kiểu đầu vào của ứng dụng. Domain tiếp tục bảo vệ bất biến như số lượng phải dương, trạng thái phải cho phép chuyển đổi hoặc tổng tiền phải được tính từ các thành phần hợp lệ.

Một quy tắc có thể cần kiểm tra ở nhiều lớp vì các lớp có mục tiêu khác nhau. Ví dụ, adapter xác nhận `quantity` là số nguyên dương để phản hồi request rõ ràng; domain entity vẫn phải bảo vệ bất biến đó để không thể bị phá vỡ khi được gọi từ job, message consumer hoặc một use case nội bộ khác.

### 8.1. Ví dụ xác thực dữ liệu đầu vào

Ví dụ dưới đây giả định bước parse/schema trước đó đã xác nhận payload là object và `name` là chuỗi. Trong hệ thống thực tế, không nên ép dữ liệu thô từ mạng sang kiểu TypeScript rồi tin rằng kiểu đó đã được kiểm tra ở runtime.

```ts
type CreateItemInput = {
  name: string;
  quantity?: number | null;
  note?: string | null;
};

type ValidationIssue = {
  field: string;
  code: string;
  message: string;
};

type ValidatedCreateItem = {
  name: string;
  quantity: number;
  note: string | null;
};

function validateCreateItem(
  input: CreateItemInput,
): { value?: ValidatedCreateItem; issues: ValidationIssue[] } {
  const issues: ValidationIssue[] = [];

  const name = input.name.trim();
  if (name.length === 0 || name.length > 120) {
    issues.push({
      field: "name",
      code: "INVALID_LENGTH",
      message: "Tên phải có từ 1 đến 120 ký tự.",
    });
  }

  let quantity = 1;
  if (input.quantity === null) {
    issues.push({
      field: "quantity",
      code: "NULL_NOT_ALLOWED",
      message: "Số lượng không được là null.",
    });
  } else if (input.quantity !== undefined) {
    if (!Number.isInteger(input.quantity) || input.quantity < 1 || input.quantity > 1000) {
      issues.push({
        field: "quantity",
        code: "OUT_OF_RANGE",
        message: "Số lượng phải là số nguyên từ 1 đến 1000.",
      });
    } else {
      quantity = input.quantity;
    }
  }

  if (input.note !== undefined && input.note !== null && input.note.length > 500) {
    issues.push({
      field: "note",
      code: "INVALID_LENGTH",
      message: "Ghi chú không được vượt quá 500 ký tự.",
    });
  }

  if (issues.length > 0) {
    return { issues };
  }

  return {
    value: {
      name,
      quantity,
      note: input.note ?? null,
    },
    issues: [],
  };
}
```

Trong ví dụ này, `quantity` absent được áp dụng default `1`, còn `null` bị từ chối. Việc kiểm tra `undefined` và `null` riêng biệt giữ đúng hợp đồng. Nếu sản phẩm muốn `null` cũng có nghĩa “dùng mặc định”, có thể dùng toán tử nullish coalescing (`??`), nhưng cần công bố và kiểm thử semantics đó.

Tương tự, `note` absent được chuẩn hóa thành `null` trong kiểu nội bộ. Đây là lựa chọn của ứng dụng sau khi đã nhận diện hai trạng thái. Nếu cần giữ phân biệt absent và explicit null trong use case, không được chuẩn hóa chúng thành cùng một giá trị quá sớm.

## 9. Hợp đồng lỗi cho dữ liệu không hợp lệ

Khi từ chối dữ liệu, API nên trả lỗi nhất quán và đủ thông tin để client sửa request. Một response lỗi có thể dùng cấu trúc Problem Details theo RFC 9457 hoặc một format tương đương được công bố.

Ví dụ:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "Một hoặc nhiều trường không hợp lệ.",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Số lượng phải là số nguyên từ 1 đến 1000."
    },
    {
      "field": "currency",
      "code": "UNSUPPORTED_VALUE",
      "message": "Mã tiền tệ không được hỗ trợ."
    }
  ]
}
```

Hợp đồng lỗi nên quy định:

- HTTP status hoặc loại lỗi tương ứng.
- Mã lỗi ổn định để client xử lý theo chương trình.
- Tên trường hoặc đường dẫn dữ liệu bị lỗi.
- Thông điệp dễ hiểu dành cho người phát triển hoặc người dùng, tùy API.
- Lỗi nào có thể sửa bằng cách gửi lại request và lỗi nào cần thay đổi trạng thái/quyền.
- Có thể trả nhiều lỗi trong một response hay chỉ lỗi đầu tiên.
- Request/correlation ID để hỗ trợ điều tra.

Không nên yêu cầu client phân tích chuỗi `message` tự do để xác định lỗi. Chuỗi có thể đổi theo ngôn ngữ hoặc cách diễn đạt; `code` cần ổn định. Cũng không nên trả stack trace, tên bảng, SQL, token, secret hoặc chi tiết nội bộ có thể gây lộ thông tin.

### 9.1. Phân biệt lỗi dữ liệu với lỗi có thể thử lại

Dữ liệu sai thường là lỗi không thể khắc phục chỉ bằng cách gửi lại cùng request. Client cần sửa đầu vào. Lỗi mạng tạm thời, quá tải hoặc một số lỗi dịch vụ có thể được thử lại theo chính sách. Nếu API trả cùng một mã lỗi chung cho cả hai loại, client có thể retry vô ích hoặc bỏ qua một lỗi có thể khôi phục.

Hợp đồng nên nêu rõ retryability, `Retry-After` nếu áp dụng và yêu cầu idempotency khi retry có thể lặp tác dụng phụ. Lỗi validation không nên được retry tự động với payload không đổi.

## 10. Trường không biết và dữ liệu mở rộng

Khi hợp đồng phát triển, consumer có thể nhận một trường mới mà phiên bản hiện tại chưa biết. Hành vi cần được xác định:

- Với payload JSON mở rộng, consumer có thể bỏ qua trường không nhận diện nếu schema và chính sách bảo mật cho phép.
- Với dữ liệu nhạy cảm hoặc lệnh có tác động an toàn, có thể cần từ chối trường không biết để tránh hiểu sai ý định.
- Với enum, consumer nên có cách xử lý giá trị chưa biết nếu hợp đồng cho phép enum mở rộng.
- Với trường bắt buộc mới, không thể giả định consumer cũ sẽ hiểu hoặc tạo ra trường đó.

Không nên mặc định “bỏ qua mọi thứ không biết” cho mọi loại hợp đồng. Nếu một trường lạ có thể làm thay đổi quyền, số tiền hoặc hành vi quan trọng, từ chối có kiểm soát có thể an toàn hơn. Hãy quy định chính sách theo endpoint, message type và mức độ rủi ro.

## 11. Quy tắc null và default trong cơ sở dữ liệu

Quy tắc API không nhất thiết giống hoàn toàn quy tắc lưu trữ. Ví dụ, API có thể coi absent là giữ nguyên và `null` là xóa; tầng persistence có thể lưu cả hai trạng thái cuối cùng thành SQL `NULL` sau khi xử lý cập nhật.

SQL `NULL` biểu thị giá trị chưa biết/không có theo semantics của SQL và không giống chuỗi rỗng hoặc số 0. Các phép so sánh thông thường với `NULL` không trả về true/false như giá trị thường mà dùng logic ba giá trị; cần dùng `IS NULL` hoặc `IS NOT NULL`. `DEFAULT` trong database thường được áp dụng khi cột được bỏ khỏi câu lệnh INSERT hoặc dùng từ khóa `DEFAULT`; truyền `NULL` tường minh không tự động kích hoạt default và có thể bị từ chối nếu cột `NOT NULL`.

Ví dụ:

```sql
CREATE TABLE inventory_item (
  id BIGINT PRIMARY KEY,
  quantity INTEGER NOT NULL DEFAULT 0,
  description TEXT NULL
);
```

- INSERT bỏ qua `quantity`: database có thể điền `0` theo default.
- INSERT gửi `quantity = NULL`: vi phạm `NOT NULL`.
- `description = NULL`: được phép vì cột nullable.
- `description = ''`: là chuỗi rỗng, khác với SQL `NULL`.

Ứng dụng cần chủ động chuyển đổi giữa semantics của API và database. Không nên để chi tiết `DEFAULT` hoặc `NULL` của một bảng tự trở thành hợp đồng công khai cho mọi consumer.

## 12. Versioning khi thay đổi quy tắc null hoặc default

Thay đổi quy tắc null và default có thể là breaking change ngay cả khi schema không đổi.

Ví dụ:

- Trước đây `nickname: null` được chấp nhận và lưu là chưa có biệt danh; phiên bản mới từ chối `null`.
- Trước đây absent `currency` dùng default theo cửa hàng; phiên bản mới dùng tiền tệ theo tài khoản.
- Trước đây `null` trong PATCH xóa trường; phiên bản mới hiểu là giữ nguyên.
- Trước đây `quantity` absent được đặt thành `1`; phiên bản mới yêu cầu client gửi rõ giá trị.

Các thay đổi này làm thay đổi hành vi của consumer. Trước khi triển khai, cần xác định client nào gửi `null`, client nào dựa vào default, và dữ liệu hiện có có thỏa quy tắc mới không.

Một kế hoạch chuyển đổi có thể gồm:

1. Đo và ghi nhận cách client hiện tại gửi absent, `null` và các giá trị mặc định.
2. Công bố quy tắc mới, mã lỗi mới hoặc trường mới nếu cần.
3. Triển khai consumer/server có thể xử lý cả dạng cũ và mới trong thời gian chuyển tiếp.
4. Cập nhật client để gửi dữ liệu theo hợp đồng mới.
5. Theo dõi telemetry và log có kiểm soát để xác nhận không còn client phụ thuộc hành vi cũ.
6. Ngừng hỗ trợ semantics cũ sau thời gian deprecation đã công bố.

Không nên thay default có ảnh hưởng đến dữ liệu đã lưu mà không đánh giá migration. Nếu default chỉ áp dụng khi tạo mới, các bản ghi cũ có thể giữ giá trị khác. Hãy xác định rõ default là quy tắc khởi tạo hay quy tắc động được tính lại mỗi lần đọc.

## 13. Kiểm thử các trường hợp biên

Kiểm thử hợp đồng nên bao gồm các trạng thái dữ liệu quan trọng, không chỉ một ví dụ hợp lệ.

### 13.1. Ma trận kiểm thử cho một trường

Với trường `quantity` có quy tắc “absent dùng default 1, null bị từ chối, số nguyên từ 1 đến 1000 được chấp nhận”, có thể lập bảng:

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| Thuộc tính bị thiếu | Chấp nhận, áp dụng `1` |
| `null` | Từ chối `NULL_NOT_ALLOWED` |
| `0` | Từ chối `OUT_OF_RANGE` |
| `1` | Chấp nhận |
| `1000` | Chấp nhận |
| `1001` | Từ chối `OUT_OF_RANGE` |
| `1.5` | Từ chối `INTEGER_REQUIRED` |
| `"2"` | Từ chối `TYPE_MISMATCH` nếu không có coercion trong hợp đồng |
| `true` | Từ chối `TYPE_MISMATCH` |

Ma trận giúp producer, consumer và tester thống nhất cách xử lý các giá trị biên.

### 13.2. Các lớp kiểm thử

- **Unit test cho parser/normalizer:** xác nhận absent, `null`, default và coercion được xử lý đúng.
- **Schema test:** xác nhận required, nullable, type, range, enum và format theo schema công bố.
- **Contract test:** xác nhận response lỗi, mã lỗi và default thực tế khớp tài liệu.
- **Domain test:** xác nhận bất biến nghiệp vụ không thể bị phá vỡ khi gọi từ bất kỳ adapter nào.
- **Integration test:** xác nhận serializer, database mapping và API gateway không làm mất khác biệt absent/null.
- **Compatibility test:** kiểm tra client/consumer cũ khi nhận response mới và server mới khi nhận request từ client cũ.

Nên kiểm thử cả đường đi tạo mới, cập nhật một phần, cập nhật toàn bộ và message consumer nếu các đường này có semantics khác nhau.

## 14. Checklist viết hợp đồng dữ liệu rõ ràng

Với mỗi trường dữ liệu, hãy ghi:

- [ ] Trường có bắt buộc xuất hiện không?
- [ ] Trường có chấp nhận `null` không?
- [ ] Nếu `null` được chấp nhận, ý nghĩa chính xác là gì?
- [ ] Nếu trường absent, server giữ nguyên, bỏ qua, áp dụng default hay từ chối?
- [ ] Giá trị mặc định là gì, ai có thẩm quyền áp dụng và áp dụng ở thời điểm nào?
- [ ] `""`, `0` và `false` có phải giá trị hợp lệ không?
- [ ] Kiểu, định dạng, miền giá trị, đơn vị và độ dài được quy định thế nào?
- [ ] Dữ liệu sai được từ chối bằng mã lỗi nào và client cần làm gì tiếp theo?
- [ ] Trường không biết hoặc enum value chưa biết được xử lý ra sao?
- [ ] Quy tắc có khác nhau giữa create, replace, partial update và event không?
- [ ] Có kiểm thử cho absent, `null`, default, giá trị biên và dữ liệu sai không?
- [ ] Thay đổi quy tắc có tương thích với client và dữ liệu cũ không?

## 15. Những sai lầm thường gặp

**Coi absent và `null` là giống nhau mà không công bố:** client không thể biết nên bỏ trường hay gửi `null` để đạt kết quả mong muốn. Hãy mô tả từng trạng thái và hành vi.

**Dùng giá trị falsy để phát hiện thiếu:** `0`, `false` và chuỗi rỗng có thể là dữ liệu hợp lệ hoặc có quy tắc riêng. Kiểm tra sự hiện diện và kiểu rõ ràng.

**Áp dụng default cho dữ liệu sai:** default không phải công cụ che giấu lỗi validation. Chỉ áp dụng khi trường absent theo hợp đồng; giá trị sai cần được xử lý theo quy tắc đã công bố.

**Để client và server tự chọn default riêng:** điều này có thể tạo kết quả khác nhau giữa giao diện và nghiệp vụ. Xác định một nơi có thẩm quyền và trả lại giá trị thực tế khi cần.

**Dựa vào JSON Schema `default` để tự điền:** keyword này không bảo đảm validator sẽ sửa payload. Phải triển khai và kiểm thử bước áp dụng default.

**Dùng `null` làm nhiều ý nghĩa trong cùng một thao tác:** cùng một trường lúc thì xóa, lúc thì không biết, lúc thì giữ nguyên sẽ làm API khó dùng. Nếu cần nhiều hành động, hãy biểu diễn chúng bằng thao tác hoặc kiểu dữ liệu rõ ràng.

**Để lộ lỗi nội bộ:** trả stack trace hoặc thông báo từ database có thể làm lộ cấu trúc. Trả mã lỗi ổn định và thông tin vừa đủ để sửa request.

**Chỉ kiểm thử dữ liệu hợp lệ:** nhiều lỗi tương thích xuất hiện ở absent, `null`, giá trị biên, enum mới hoặc serializer. Hãy xây dựng ma trận trường hợp biên.

## 16. Kết luận

Hợp đồng cộng tác cần mô tả chính xác sự khác nhau giữa trường bị thiếu, `null` và giá trị cụ thể; nêu rõ khi nào default được áp dụng và nơi nào có thẩm quyền áp dụng; đồng thời xác định cách từ chối dữ liệu không hợp lệ. Các quy tắc này phải nhất quán giữa schema, API, domain, database, message và kiểm thử.

Khi những trường hợp biên được công bố rõ ràng, producer và consumer không phải suy đoán ý nghĩa dữ liệu của nhau. Mỗi thành phần có thể xác thực đầu vào tại ranh giới, bảo vệ bất biến bên trong và thay đổi cách triển khai mà không làm các bên cộng tác hiểu khác hợp đồng.
