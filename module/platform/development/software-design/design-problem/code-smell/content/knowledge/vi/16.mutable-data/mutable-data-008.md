# Kiểm chứng bất biến, thời điểm cập nhật và quan hệ giữa các trường

**Mutable Data** (dữ liệu khả biến) trở thành một *code smell* khi trạng thái có thể thay đổi từ nhiều nơi, vào nhiều thời điểm, mà các bên không cùng hiểu **điều kiện để dữ liệu hợp lệ**. Một field riêng lẻ có thể trông đúng kiểu nhưng kết hợp với các field khác lại nói lên một sự thật sai: email vừa đổi nhưng vẫn được đánh dấu đã xác minh, số tiền đã hoàn lớn hơn số tiền đã thu, hoặc thời điểm “cập nhật cuối” đi lùi so với lần thay đổi trước.

Trong chương **Dữ liệu khả biến** của học phần Code Smell, mục tiêu không phải xóa mọi phép gán. Ta cần xác định **bất biến nào phải đúng**, **thao tác nào được phép thay đổi nhiều field như một đơn vị**, **thời điểm nào được dùng cho quyết định**, và **ai sở hữu trạng thái đó**. Đây là cách đánh giá code smell theo ngữ cảnh, test và bằng chứng bảo trì, thay vì refactor máy móc. Mutable Data còn có thể kéo theo Duplicate Code, Feature Envy hoặc Shotgun Surgery khi nhiều caller tự cập nhật cùng một cụm field.

Sau bài học, bạn có thể:

- Phân biệt tính hợp lệ của **từng field** và **bất biến liên trường**.
- Xác định *thời điểm sự kiện*, *thời điểm ghi*, *phiên bản trạng thái* và ý nghĩa của cập nhật không đồng bộ.
- Nhận diện trường hợp dữ liệu bị thay đổi từng phần, giữ tham chiếu mutable hoặc ghi đè do hai request cùng làm việc.
- Thiết kế thao tác có tên nghiệp vụ, snapshot và cập nhật có điều kiện để giảm số đường ghi không an toàn.
- Viết characterization test cho hành vi đúng, giá trị biên, thứ tự lỗi và tình huống sự kiện đến muộn.

## 1. Vì sao mỗi field đúng vẫn có thể tạo trạng thái sai?

Xét hồ sơ liên lạc của một khách hàng:

```ts
type EmailProfileRecord = {
  email: string;
  emailVerifiedAtMs: number | null;
  updatedAtMs: number;
  revision: number;
};
```

Một bản ghi như sau không lỗi kiểu, nhưng có vấn đề về **ý nghĩa**:

```ts
const profile: EmailProfileRecord = {
  email: "new@example.com",
  emailVerifiedAtMs: 1_700_000_000_000,
  updatedAtMs: 1_699_000_000_000,
  revision: 5,
};
```

`email` là chuỗi; hai timestamp là số; `revision` cũng là số. Nhưng thời điểm đã xác minh lại **sau** thời điểm cập nhật cuối. Quan trọng hơn: dấu xác minh có thể thuộc về **địa chỉ email cũ** trước khi người dùng đổi sang `new@example.com`. Không thể phát hiện lỗi này nếu chỉ kiểm tra mỗi giá trị bằng một setter riêng.

Để đánh giá Mutable Data, đặt ba câu hỏi đồng thời:

1. **Bất biến:** điều gì phải luôn đúng ở mọi trạng thái đã cam kết? Một lần thay email có phải xóa trạng thái xác minh không?
2. **Thời điểm:** khi nào trạng thái bắt đầu có hiệu lực? Nếu xác minh hoàn tất sau khi người dùng đổi email, có được dùng kết quả cũ không?
3. **Quan hệ:** những field nào phải cập nhật hoặc được kiểm tra **cùng một thao tác**? `email`, `emailVerifiedAtMs`, `updatedAtMs` và `revision` có cần đi cùng nhau không?

Một lớp có mutable state không tự nó là lỗi. Bộ đếm trong vòng lặp, buffer I/O, cache có chính sách nhất quán và aggregate có API điều khiển rõ ràng đều có thể dùng trạng thái khả biến hợp lý. Mùi mã xuất hiện khi **không biết ai có thể sửa gì, vào lúc nào, và những trường hợp nào sẽ bị chặn**.

## 2. Đặt hợp đồng trước: bất biến, thao tác và ý nghĩa thời gian

Ví dụ xuyên suốt dùng TypeScript. Ta giả định một hồ sơ có email chính, dấu xác minh và phiên bản. Các quy tắc sau là **quy ước để học kỹ thuật**, không phải chính sách xác minh email đầy đủ của một sản phẩm:

1. Email được `trim()` và không được rỗng. Ví dụ chưa kiểm tra cú pháp RFC, khả năng nhận thư hay quy tắc chữ hoa/chữ thường của địa chỉ email.
2. `createdAtMs` là timestamp ban đầu, số nguyên an toàn không âm theo mili-giây từ Unix epoch. `updatedAtMs` không được nhỏ hơn `createdAtMs` và không được **đi lùi** qua các lần thay đổi thành công.
3. `emailVerifiedAtMs` là `null` nếu email hiện tại chưa được xác minh. Khi có giá trị, nó phải là timestamp hợp lệ, không trước `createdAtMs` và không sau `updatedAtMs`.
4. **Đổi sang email khác:** thay email, đặt `emailVerifiedAtMs = null`, ghi `updatedAtMs` của thao tác, tăng `revision` đúng một đơn vị.
5. **Đổi sang cùng email đã chuẩn hóa:** là *no-op*, không làm mất xác minh, không đổi timestamp hoặc revision; nhưng timestamp đầu vào vẫn phải hợp lệ và không lùi.
6. **Xác minh:** yêu cầu email và revision khớp snapshot đã phát hành trước đó, email chưa được xác minh, và timestamp sự kiện không trước `updatedAtMs`. Khi thành công, đặt `emailVerifiedAtMs` và `updatedAtMs` bằng **cùng timestamp**, tăng revision đúng một lần.
7. Tất cả cập nhật lỗi phải giữ nguyên trạng thái. Version tăng không được vượt miền số nguyên an toàn.

`revision` dùng để phát hiện thao tác dựa trên trạng thái cũ; hai thao tác có thể cùng mili-giây nên **không thể chỉ dùng timestamp để xác định thứ tự**. Trong hệ thống thật, xác minh email còn cần mã/token có thời hạn, xác thực danh tính và kiểm soát replay tại application service. Chỉ cung cấp `expectedEmail` và `expectedRevision` **không phải** là một cơ chế xác thực người dùng.

| Trường / nhóm | Bất biến cần xét | Khi nào thay đổi? |
| --- | --- | --- |
| `email` | Chuỗi sau chuẩn hóa, không rỗng | Khi chủ thể yêu cầu đổi email |
| `emailVerifiedAtMs` | `null` hoặc thời điểm xác minh của **email hiện tại** | Reset cùng email khi đổi; đặt cùng timestamp của lần xác minh |
| `updatedAtMs` | Timestamp hợp lệ, đơn điệu không giảm | Khi có một thay đổi trạng thái thật sự |
| `revision` | Số nguyên an toàn không âm, tăng cho mỗi thay đổi thành công | Cùng thao tác với các field được cập nhật |
| `createdAtMs` | Timestamp hợp lệ, không đổi | Lúc tạo hồ sơ |

Lưu ý: “đồng nhất thời gian cập nhật” là một phần hợp đồng **của ví dụ**. Hệ thống có thể cần lưu riêng `occurredAt` (lúc sự kiện xảy ra) và `recordedAt` (lúc server nhận), hoặc hỗ trợ sự kiện đến muộn bằng xử lý lịch sử. Không được ép tất cả hệ thống dùng một timestamp duy nhất mà chưa xác định ngữ nghĩa.

## 3. Trước refactoring: mỗi field có thể bị sửa riêng

Một kiểu data class thường chỉ có các trường public và để các service tự phối hợp:

```ts
type EmailProfileSnapshot = Readonly<{
  email: string;
  emailVerifiedAtMs: number | null;
  createdAtMs: number;
  updatedAtMs: number;
  revision: number;
}>;

function normalizeEmail(raw: string): string {
  const email = raw.trim();
  if (email.length === 0) {
    throw new Error("EMPTY_EMAIL");
  }
  return email;
}

function requireInitialTime(atMs: number): void {
  if (!Number.isSafeInteger(atMs) || atMs < 0) {
    throw new Error("INVALID_TIMESTAMP");
  }
}

function requireTransitionTime(atMs: number, previousMs: number): void {
  requireInitialTime(atMs);
  if (atMs < previousMs) {
    throw new Error("TIME_MOVED_BACKWARDS");
  }
}

function requireRevisionCapacity(revision: number): void {
  if (!Number.isSafeInteger(revision) || revision < 0 ||
      revision >= Number.MAX_SAFE_INTEGER) {
    throw new Error("REVISION_OVERFLOW");
  }
}
```

Lớp trước refactoring vẫn có factory/constructor tạo dữ liệu ban đầu hợp lệ, nhưng các field đều mutable từ bên ngoài:

```ts
class EmailProfileBefore {
  email: string;
  emailVerifiedAtMs: number | null = null;
  updatedAtMs: number;
  revision = 0;

  constructor(
    rawEmail: string,
    readonly createdAtMs: number
  ) {
    this.email = normalizeEmail(rawEmail);
    requireInitialTime(createdAtMs);
    this.updatedAtMs = createdAtMs;
  }

  snapshot(): EmailProfileSnapshot {
    return {
      email: this.email,
      emailVerifiedAtMs: this.emailVerifiedAtMs,
      createdAtMs: this.createdAtMs,
      updatedAtMs: this.updatedAtMs,
      revision: this.revision,
    };
  }
}
```

Hai service có thể viết các hàm chuyển trạng thái tương đối đúng nhưng **không khóa được mọi đường ghi**:

```ts
function changeEmailBefore(
  profile: EmailProfileBefore,
  nextRawEmail: string,
  changedAtMs: number
): void {
  const nextEmail = normalizeEmail(nextRawEmail);
  requireTransitionTime(changedAtMs, profile.updatedAtMs);
  if (nextEmail === profile.email) return;
  requireRevisionCapacity(profile.revision);

  profile.email = nextEmail;
  profile.emailVerifiedAtMs = null;
  profile.updatedAtMs = changedAtMs;
  profile.revision += 1;
}

function verifyEmailBefore(
  profile: EmailProfileBefore,
  expectedEmail: string,
  expectedRevision: number,
  verifiedAtMs: number
): void {
  if (expectedEmail !== profile.email ||
      expectedRevision !== profile.revision) {
    throw new Error("STALE_VERIFICATION");
  }
  if (profile.emailVerifiedAtMs !== null) {
    throw new Error("ALREADY_VERIFIED");
  }
  requireTransitionTime(verifiedAtMs, profile.updatedAtMs);
  requireRevisionCapacity(profile.revision);

  profile.emailVerifiedAtMs = verifiedAtMs;
  profile.updatedAtMs = verifiedAtMs;
  profile.revision += 1;
}
```

Các hàm trên kiểm tra điều kiện trước khi cập nhật, song API của `EmailProfileBefore` vẫn cho phép caller bỏ qua hoàn toàn:

```ts
const oldProfile = new EmailProfileBefore("a@example.com", 1000);
changeEmailBefore(oldProfile, "b@example.com", 2000);

// Một controller khác có thể lách toàn bộ quy tắc:
oldProfile.email = "c@example.com";
oldProfile.emailVerifiedAtMs = 1500;
oldProfile.updatedAtMs = 1200; // Đi lùi so với cập nhật ở 2000.
// revision vẫn là 1, không phản ánh thay đổi vừa xảy ra.
```

Vấn đề không chỉ là “public field xấu”. Khi một thay đổi phải **đồng bộ email, dấu xác minh, timestamp và revision**, việc công khai chúng cho nhiều caller khiến một bản cập nhật rất dễ bị chia nhỏ. Các kiểm tra có thể lặp trong controller, worker và job. Thay đổi quy tắc reset verification sau đổi email sẽ phải đi tìm mọi đường ghi, tạo nguy cơ Shotgun Surgery.

## 4. Sau refactoring: đóng gói nhóm trường và thao tác có nghĩa

Một hướng cải thiện là chuyển các trường về **quyền sở hữu của một đối tượng**, chỉ công khai những hành động diễn đạt ý định: `changeEmail` và `verifyEmail`. Hai hành động kiểm tra mọi tiền điều kiện **trước khi viết** rồi cập nhật các field liên quan trong cùng một lời gọi đồng bộ. Caller chỉ nhận snapshot, không được giữ tham chiếu mutable đến trạng thái nội bộ.

```ts
class EmailProfile {
  #email: string;
  #emailVerifiedAtMs: number | null = null;
  #createdAtMs: number;
  #updatedAtMs: number;
  #revision = 0;

  constructor(rawEmail: string, createdAtMs: number) {
    const email = normalizeEmail(rawEmail);
    requireInitialTime(createdAtMs);
    this.#email = email;
    this.#createdAtMs = createdAtMs;
    this.#updatedAtMs = createdAtMs;
  }

  changeEmail(nextRawEmail: string, changedAtMs: number): void {
    const nextEmail = normalizeEmail(nextRawEmail);
    requireTransitionTime(changedAtMs, this.#updatedAtMs);
    if (nextEmail === this.#email) return;
    requireRevisionCapacity(this.#revision);

    this.#email = nextEmail;
    this.#emailVerifiedAtMs = null;
    this.#updatedAtMs = changedAtMs;
    this.#revision += 1;
  }

  verifyEmail(
    expectedEmail: string,
    expectedRevision: number,
    verifiedAtMs: number
  ): void {
    if (expectedEmail !== this.#email ||
        expectedRevision !== this.#revision) {
      throw new Error("STALE_VERIFICATION");
    }
    if (this.#emailVerifiedAtMs !== null) {
      throw new Error("ALREADY_VERIFIED");
    }
    requireTransitionTime(verifiedAtMs, this.#updatedAtMs);
    requireRevisionCapacity(this.#revision);

    this.#emailVerifiedAtMs = verifiedAtMs;
    this.#updatedAtMs = verifiedAtMs;
    this.#revision += 1;
  }

  snapshot(): EmailProfileSnapshot {
    return {
      email: this.#email,
      emailVerifiedAtMs: this.#emailVerifiedAtMs,
      createdAtMs: this.#createdAtMs,
      updatedAtMs: this.#updatedAtMs,
      revision: this.#revision,
    };
  }
}
```

Các dấu `#` ở đây là **private fields thật của JavaScript**; code khác không thể đổi chúng bằng `Object.assign` hoặc truy cập theo tên chuỗi thông thường. Khác với từ khóa `private` của TypeScript vốn chủ yếu được kiểm tra khi biên dịch, `#field` còn có rào chắn ở runtime. Tuy vậy, object **vẫn có state mutable hợp lệ** thông qua hai method: mục tiêu là kiểm soát thay đổi, không phải cấm thay đổi.

`snapshot()` tạo object mới chỉ chứa string, number hoặc `null`, nên sửa snapshot không đổi trạng thái bên trong. Vì snapshot không chứa mảng hoặc object lồng nhau, đây là bản sao đủ cho dữ liệu của ví dụ; nếu thêm collection mutable, cần thiết kế sao chép và ranh giới tham chiếu lại.

### Tại sao kiểm tra phải đứng trước phép gán?

Xem thao tác `changeEmail` với timestamp không hợp lệ. Nếu code viết email mới và reset verification **trước khi** kiểm tra `changedAtMs`, lỗi có thể xảy ra sau khi dữ liệu đã bị đổi dở. Cách thiết kế trên xác nhận email, thời điểm, no-op và sức chứa của revision trước rồi mới cập nhật.

Tương tự, `verifyEmail` kiểm tra **khớp email và revision** trước khi ghi thời điểm xác minh. Một phản hồi cũ dành cho địa chỉ A không thể được áp dụng cho địa chỉ B, kể cả phản hồi đến sau. Kết quả sai bị từ chối mà không làm mất dấu thời gian cập nhật hoặc tăng revision.

Vì các method này là **đồng bộ**, không có `await`, callback hay lệnh gọi ra object bên ngoài giữa các phép gán; tác vụ JavaScript khác trong cùng luồng không đọc được trạng thái dở giữa các câu lệnh đó trong điều kiện bình thường. Điều này không chứng minh tính nguyên tử của **cơ sở dữ liệu** hoặc cập nhật từ hai tiến trình, và cũng không cho phép tùy ý chèn một lệnh `await` vào giữa các phép gán sau này.

### Luồng cập nhật theo thời gian

Giả sử hồ sơ được tạo tại timestamp 1000:

| Sự kiện | Email | `emailVerifiedAtMs` | `updatedAtMs` | `revision` |
| --- | --- | ---: | ---: | ---: |
| Tạo hồ sơ | `a@example.com` | `null` | 1000 | 0 |
| Xác minh A tại 1200 | `a@example.com` | 1200 | 1200 | 1 |
| Đổi sang B tại 2000 | `b@example.com` | `null` | 2000 | 2 |
| Phản hồi xác minh A đến lúc 2100 | **Không đổi** | `null` | 2000 | 2 |
| Xác minh B đúng version tại 2300 | `b@example.com` | 2300 | 2300 | 3 |
| Nhập lại B tại 2400 | **Không đổi** | 2300 | 2300 | 3 |

Phản hồi xác minh A chứa snapshot cũ `("a@example.com", 0)` và bị từ chối vì không khớp trạng thái mới. Khi email được đổi B thành A lần nữa, token A **cũ** vẫn không được chấp nhận nếu revision đã tăng: chỉ đối chiếu chuỗi email sẽ không ngăn được chu kỳ A → B → A.

### Không phải mọi lần gọi đều là một lần sửa

`changeEmail(" b@example.com ", 2400)` khi email hiện tại đã là `b@example.com` là **no-op**. Theo hợp đồng ví dụ, không tăng revision hoặc thay `updatedAtMs`, nên việc người dùng gửi lại cùng giá trị không làm vô hiệu hóa thách thức xác minh chỉ vì một lần bấm lưu lặp. Ta vẫn kiểm tra timestamp trước no-op để không che giấu input thời gian sai. Một sản phẩm muốn ghi lại mọi **yêu cầu** chỉnh sửa có thể dùng audit log ở application service, thay vì biến `updatedAtMs` của trạng thái thành thời điểm click cuối.

## 5. Đối chiếu các bất biến và hành vi theo chiều thời gian

| Khía cạnh | Trước: `EmailProfileBefore` | Sau: `EmailProfile` | Bằng chứng cần kiểm tra |
| --- | --- | --- | --- |
| Nguồn sự thật của email | Field công khai, mọi caller có thể gán | `#email` do object quản lý | Không còn đường ghi public hoặc đường bypass |
| Dấu xác minh | Có thể giữ sau khi email đổi | `changeEmail` luôn reset khi giá trị thực sự đổi | Test email đã xác minh rồi thay email |
| Quan hệ timestamp | Caller có thể sửa `updatedAtMs` độc lập | Chỉ action có kiểm tra thời gian trước khi ghi | Test timestamp đi lùi, bằng nhau, không nguyên |
| Revision | Có thể quên tăng khi thay field | Tăng cùng một thao tác thành công | Test số lần tăng và no-op |
| Sự kiện xác minh đến muộn | Có thể gán field trực tiếp | `verifyEmail` yêu cầu đúng email và revision | Test phản hồi cũ A sau khi đổi B |
| Snapshot | Có thể trả dữ liệu hiện tại nhưng state vẫn lộ | Bản sao chỉ đọc theo ngữ nghĩa | Test sửa bản sao không đổi object |
| Tính nhất quán giữa request | Không được bảo đảm bởi class | **Vẫn chưa được** bảo đảm chỉ bằng class | Cần version check khi lưu |

Lợi ích chính của refactoring là **giảm số nơi phải hiểu một bất biến**. Không nhất thiết để mọi hệ thống dùng class có state: có thể dùng reducer thuần nhận state cũ và trả một state mới bất biến. Điều quan trọng là mọi đường ghi đều đi qua cùng một ranh giới chuyển trạng thái có kiểm chứng.

## 6. Kiểm chứng thời điểm: event time, processing time và update time

“Thời điểm cập nhật” có thể có nhiều nghĩa. Nhầm lẫn chúng là một dạng Mutable Data đặc biệt nguy hiểm trong xử lý bất đồng bộ.

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Lúc sự kiện thực tế xảy ra | Người dùng bấm xác minh lúc 10:00 |
| **Processing time** | Lúc service nhận/xử lý sự kiện | Worker nhận callback lúc 10:02 |
| **Committed/recorded time** | Lúc thay đổi được ghi nhận bền vững | Transaction DB hoàn tất lúc 10:02:01 |
| **`updatedAtMs` trong bài** | Timestamp được chọn để đại diện cho một lần đổi trạng thái có hiệu lực, đơn điệu không giảm | Ứng dụng truyền một thời điểm đã kiểm chứng vào action |
| **`revision`** | Thứ tự phiên bản, không phải đồng hồ | Hai thay đổi cùng 10:02 vẫn là revision 5 và 6 |

Ví dụ dùng một tham số `verifiedAtMs` và ghi nó vào cả `emailVerifiedAtMs` và `updatedAtMs`. Điều này đúng theo **hợp đồng giới hạn của ví dụ**. Trong hệ thống thật, email có thể được xác minh tại thời điểm người dùng click nhưng callback đến muộn. Nếu muốn lưu đúng thời điểm thực tế *và* thời điểm ghi, phải xác định hai trường riêng và quy tắc về sự kiện trễ; không tùy tiện ghi processing time như thể nó là event time.

### Một lần cập nhật, một mốc thời gian

Lỗi thường gặp:

```ts
// Không nên làm như sau khi một action cần một timestamp nhất quán:
profile.emailVerifiedAtMs = Date.now();
profile.updatedAtMs = Date.now();
```

Hai lời gọi đồng hồ có thể khác nhau. Trong ví dụ với một hành động xác minh, ta dùng một `verifiedAtMs` đã được cung cấp từ ranh giới ứng dụng và gán nó cho cả hai trường. Nếu đồng hồ của máy cung cấp sự kiện bị chỉnh lùi hoặc message đến sai thứ tự, `requireTransitionTime` phát hiện trường hợp thời điểm nhỏ hơn lần cập nhật trước. **Đơn điệu timestamp không thay thế được thứ tự phiên bản** và không tự giải quyết đồng bộ giữa nhiều máy.

### Time-of-check/time-of-use (TOCTOU)

Một hệ thống có thể kiểm tra “email vẫn là A” khi bắt đầu gửi yêu cầu xác minh, rồi nhận kết quả sau khi người dùng đã chuyển sang B. Kiểm tra ban đầu không còn đủ; cần **kiểm tra lại tại thời điểm commit**:

```mermaid
sequenceDiagram
  participant UI as Client
  participant App as ApplicationService
  participant Store as Repository
  UI->>App: Bắt đầu xác minh A (revision 0)
  App->>Store: Đọc snapshot A / revision 0
  Note over App: Gửi email / nhận token ngoài ví dụ
  UI->>App: Đổi email sang B
  App->>Store: Lưu B / revision 1
  Note over UI,App: Callback xác minh A đến muộn
  UI->>App: Xác minh A / revision 0
  App->>Store: Tải trạng thái mới nhất
  Store-->>App: B / revision 1
  App-->>UI: STALE_VERIFICATION
```

Sơ đồ minh họa ý tưởng: việc ứng dụng nhận callback và kiểm tra **đúng token, quyền và giao dịch lưu** phải được thiết kế riêng. Không nên tin rằng chỉ có địa chỉ email và revision từ client là bằng chứng xác minh email.

## 7. Characterization tests: đối chiếu hành vi và phát hiện cập nhật lỗi

Để refactor có kiểm chứng, ta thử **cùng một bộ hành vi hợp lệ** trên phiên bản dùng hàm bên ngoài và phiên bản đã đóng gói. Với code cũ, mục tiêu ban đầu là ghi lại những kết quả đã được bảo đảm; với code mới, test giúp phát hiện điều kiện bị đổi, timestamp khác nhau hoặc phiên bản bị tăng sai.

Ví dụ dùng Vitest. Các kiểu và class/hàm `EmailProfileBefore`, `EmailProfile` đã được khai báo ở trên hoặc được import trong module test:

```ts
import { describe, expect, it } from "vitest";

type ProfileActions = {
  snapshot(): EmailProfileSnapshot;
  changeEmail(nextEmail: string, changedAtMs: number): void;
  verifyEmail(
    expectedEmail: string,
    expectedRevision: number,
    verifiedAtMs: number
  ): void;
};

function beforeAdapter(email: string, atMs: number): ProfileActions {
  const data = new EmailProfileBefore(email, atMs);
  return {
    snapshot: () => data.snapshot(),
    changeEmail: (next, time) => changeEmailBefore(data, next, time),
    verifyEmail: (expected, revision, time) =>
      verifyEmailBefore(data, expected, revision, time),
  };
}

const variants: Array<{
  name: string;
  create: (email: string, atMs: number) => ProfileActions;
}> = [
  { name: "trước: hàm ngoài dữ liệu", create: beforeAdapter },
  { name: "sau: object sở hữu thay đổi", create: (e, t) => new EmailProfile(e, t) },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("khởi tạo email chuẩn hóa và chưa xác minh", () => {
      const profile = variant.create(" a@example.com ", 1000);
      expect(profile.snapshot()).toEqual({
        email: "a@example.com",
        emailVerifiedAtMs: null,
        createdAtMs: 1000,
        updatedAtMs: 1000,
        revision: 0,
      });
    });

    it("xác minh cập nhật cả hai thời điểm và revision", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      expect(profile.snapshot()).toEqual({
        email: "a@example.com",
        emailVerifiedAtMs: 1200,
        createdAtMs: 1000,
        updatedAtMs: 1200,
        revision: 1,
      });
    });

    it("đổi email reset xác minh và tăng revision một lần", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      profile.changeEmail(" b@example.com ", 1500);

      expect(profile.snapshot()).toMatchObject({
        email: "b@example.com",
        emailVerifiedAtMs: null,
        updatedAtMs: 1500,
        revision: 2,
      });
    });

    it("đổi sang cùng email là no-op, không xóa xác minh", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      const before = profile.snapshot();

      profile.changeEmail(" a@example.com ", 1300);
      expect(profile.snapshot()).toEqual(before);
    });

    it("phản hồi xác minh cũ không thể xác minh email mới", () => {
      const profile = variant.create("a@example.com", 1000);
      const oldChallenge = profile.snapshot();
      profile.changeEmail("b@example.com", 1500);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail(
        oldChallenge.email, oldChallenge.revision, 1600
      )).toThrow("STALE_VERIFICATION");
      expect(profile.snapshot()).toEqual(before);
    });

    it("A -> B -> A không làm token A cũ hợp lệ lại", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.changeEmail("b@example.com", 1500);
      profile.changeEmail("a@example.com", 1600);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail("a@example.com", 0, 1700))
        .toThrow("STALE_VERIFICATION");
      expect(profile.snapshot()).toEqual(before);
    });

    it("timestamp đi lùi hoặc không nguyên không làm đổi state", () => {
      const profile = variant.create("a@example.com", 1000);
      const before = profile.snapshot();

      expect(() => profile.changeEmail("b@example.com", 999))
        .toThrow("TIME_MOVED_BACKWARDS");
      expect(() => profile.changeEmail("b@example.com", Number.NaN))
        .toThrow("INVALID_TIMESTAMP");
      expect(() => profile.changeEmail("b@example.com", 1000.5))
        .toThrow("INVALID_TIMESTAMP");
      expect(profile.snapshot()).toEqual(before);
    });

    it("xác minh hai lần với phiên bản hiện tại bị từ chối", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail("a@example.com", 1, 1300))
        .toThrow("ALREADY_VERIFIED");
      expect(profile.snapshot()).toEqual(before);
    });

    it("email mới rỗng bị từ chối mà không ghi dở", () => {
      const profile = variant.create("a@example.com", 1000);
      const before = profile.snapshot();
      expect(() => profile.changeEmail("   ", 1200))
        .toThrow("EMPTY_EMAIL");
      expect(profile.snapshot()).toEqual(before);
    });
  });
}
```

Những test này bao phủ **kết quả**, **thời điểm**, **phiên bản** và **trạng thái sau lỗi**. Việc dùng các kỳ vọng cụ thể (chứ không chỉ so sánh trước với sau) quan trọng vì hai implementation có thể cùng mắc một lỗi nghiệp vụ. Có thể thêm các ca tạo hồ sơ với timestamp âm, số quá lớn, email rỗng, xác minh ở cùng mili-giây và revision ở giá trị biên khi phù hợp.

### Kiểm thử riêng đường ghi mà refactoring chủ động chặn

Mặc dù các hàm `changeEmailBefore` và `verifyEmailBefore` giữ được hợp đồng, **các field public cũ không được bảo vệ**:

```ts
it("lớp cũ có đường ghi bỏ qua revision và reset verification", () => {
  const old = new EmailProfileBefore("a@example.com", 1000);
  verifyEmailBefore(old, "a@example.com", 0, 1200);

  old.email = "b@example.com";
  expect(old.emailVerifiedAtMs).toBe(1200); // Sai ngữ nghĩa nhưng vẫn tồn tại.
  expect(old.revision).toBe(1);
});

it("sửa snapshot mới không làm đổi private state", () => {
  const current = new EmailProfile("a@example.com", 1000);
  const external = current.snapshot();
  (external as { email: string }).email = "intruder@example.com";

  expect(current.snapshot().email).toBe("a@example.com");
  expect(current.snapshot().revision).toBe(0);
});
```

Đổi public field thành private và buộc mọi caller qua method là một **siết chặt giao diện có chủ đích**, không nhất thiết tương đương với toàn bộ hành vi đã có nếu code ngoài hiện dựa vào các phép gán trực tiếp. Vì thế cần tìm caller và xây dựng lộ trình chuyển đổi. Trong môi trường thực, compiler, ORM và framework serialization có thể yêu cầu cách tái tạo đối tượng khác.

### Những điều bộ test đơn vị không thể chứng minh

Test trên không chứng minh token xác minh thực sự thuộc người nhận email, không chống request giả mạo, không chứng minh đồng hồ đáng tin và không bảo vệ hai bản sao của profile đang được xử lý đồng thời trên nhiều server. Những điều đó đòi hỏi **kiểm thử ranh giới tích hợp, phân quyền và transaction** phù hợp. Bài này minh họa cách tổ chức state và kiểm tra tương đương trên những đường gọi đã xác định.

## 8. Khi hai request cùng sửa: revision phải được kiểm tra ở nơi lưu

`EmailProfile.verifyEmail` kiểm tra revision trên **instance hiện tại**. Nhưng hai request có thể cùng nạp bản ghi revision 7, mỗi request tạo một instance riêng và đều chuyển thành revision 8. Nếu repository ghi bản cuối không có điều kiện, cập nhật thứ nhất bị ghi đè, dù **mỗi object riêng lẻ đều hợp lệ**.

```text
Database: email=A, revision=7

Request 1                         Request 2
  đọc A / revision 7                đọc A / revision 7
  đổi sang B / revision 8           xác minh A / revision 8
  lưu thành công                    lưu sau, ghi đè B

Kết quả cuối có thể phản ánh thao tác cũ, dù request 1 đã báo thành công.
```

Một lựa chọn là **optimistic concurrency control**: repository ghi chỉ khi phiên bản dưới database vẫn bằng phiên bản đã nạp. Giả sử `loadedRevision` là revision ban đầu và `next` là snapshot sau hành động:

```sql
UPDATE customer_email_profiles
SET
  email = :next_email,
  email_verified_at_ms = :next_verified_at,
  updated_at_ms = :next_updated_at,
  revision = :next_revision
WHERE id = :profile_id
  AND revision = :loaded_revision;
```

Ứng dụng phải kiểm tra **số bản ghi được cập nhật**: bằng 1 là ghi thành công; bằng 0 nghĩa là đã bị sửa hoặc không còn tồn tại, cần xử lý conflict theo use case, thường tải lại và quyết định retry/từ chối. Kiểu SQL ở trên chỉ minh họa pattern: cú pháp binding, transaction, index và cách phân biệt “không tìm thấy” với “phiên bản sai” tùy công nghệ.

Nếu dùng retry, **không tự phát lại thao tác xác minh cũ trên trạng thái mới** mà không kiểm tra token, email và revision lại. Retry một sự kiện đã cũ có thể vô tình xác minh sai địa chỉ. Với thay email, cách giải quyết conflict cần tính đến thứ tự yêu cầu, quyền của người dùng và phản hồi UI.

| Cấp bảo vệ | Bảo vệ điều gì? | Không tự giải quyết điều gì? |
| --- | --- | --- |
| `#private fields` | Ngăn sửa trực tiếp state nội bộ | Request khác đang giữ bản sao object |
| Chuyển trạng thái đồng bộ | Tránh ghi dở trên một instance khi lỗi validation | Lost update giữa hai transaction |
| `revision` trong object | Phát hiện sự kiện cũ dựa trên snapshot của instance đó | Ghi đè nếu repository bỏ qua version |
| `WHERE revision = expected` khi lưu | Ngăn một số trường hợp lost update | Tính đúng của token, quyền, side effect ngoài DB |
| Transaction / outbox / idempotency khi cần | Điều phối cập nhật và sự kiện liên quan | Tự xác định quy tắc nghiệp vụ đúng |

Khi yêu cầu cập nhật DB và phát email xác nhận, không nên gửi thành công **trước khi chắc chắn lưu trạng thái được cam kết**, nếu một lần gửi thất bại/ghi thất bại sẽ làm người dùng nhận thông tin sai. Một ứng dụng thực tế có thể dùng transaction và outbox để liên kết thay đổi dữ liệu với sự kiện cần phát, rồi xử lý retry/idempotency ở worker.

## 9. Những dấu hiệu Mutable Data dễ bị bỏ qua

### 9.1. Cập nhật nhiều trường bằng setter rời rạc

Một phương thức `setEmail` không biết khi nào phải reset `emailVerifiedAtMs`; `setVerifiedAt` không biết timestamp có thuộc email hiện tại không. Dùng các method `changeEmail` và `verifyEmail` không chỉ đặt tên đẹp hơn mà còn đặt **bất biến liên trường** ở nơi sở hữu dữ liệu.

### 9.2. Getter trả tham chiếu mutable

Ngay cả khi các field chính được đánh dấu private, object lồng nhau vẫn có thể bị sửa qua getter:

```ts
type Preference = { channel: string; enabled: boolean };

class MutablePreferences {
  private settings: Preference[] = [
    { channel: "email", enabled: true },
  ];

  list(): ReadonlyArray<Preference> {
    return this.settings; // Vẫn lộ reference đến object con.
  }
}

const settings = new MutablePreferences().list();
(settings[0] as Preference).enabled = false;
```

`ReadonlyArray` và `Readonly<T>` thường là cam kết tại lúc kiểm tra kiểu TypeScript, không khóa object ở runtime hoặc bảo vệ dữ liệu lồng nhau. Với collection, cân nhắc snapshot sao chép phần tử, value objects bất biến hoặc API chỉ cung cấp các truy vấn cần thiết. Việc sao chép sâu mọi thứ cũng có chi phí và có thể làm mất identity cần thiết, vì vậy phải hiểu cấu trúc dữ liệu trước khi chọn.

### 9.3. Lưu dữ liệu suy ra mà không đồng bộ

Ví dụ một profile có `isVerified` lưu riêng cùng `emailVerifiedAtMs`:

```ts
type WeakVerificationState = {
  emailVerifiedAtMs: number | null;
  isVerified: boolean;
};

const state: WeakVerificationState = {
  emailVerifiedAtMs: null,
  isVerified: true, // Hai field nói hai điều trái nhau.
};
```

Nếu `isVerified` chỉ có nghĩa `emailVerifiedAtMs !== null`, hãy cân nhắc **tính ra khi đọc** thay vì giữ hai nguồn sự thật. Nhưng nếu `isVerified` là trạng thái phê duyệt từ cơ quan bên ngoài, nó không còn đồng nghĩa với timestamp; phải đặt tên và mô hình hóa ràng buộc đúng.

### 9.4. Sửa dữ liệu dùng chung ngoài chủ sở hữu

Hai service giữ reference đến cùng một object mutable và tự thay đổi nó. Service A tưởng rằng object chưa xác minh, trong khi service B vừa sửa dấu xác minh. Việc chia sẻ reference mà không có API quản lý state, vòng đời và cơ chế đồng bộ có thể khiến test phụ thuộc thứ tự chạy.

Trong một số cấu trúc như UI state, cache hoặc game loop, mutable state có thể hợp lý để tối ưu. Nhưng ranh giới cập nhật cần rõ: immutable replacement, reducer, state machine hoặc command có kiểm chứng có thể giúp quản lý việc thay đổi; không nhất thiết mọi lần sửa phải dùng class.

### 9.5. Nhầm thời gian hệ thống với thứ tự nghiệp vụ

`Date.now()` không bảo đảm hai máy luôn đồng hồ đồng bộ, và hai lần cập nhật có thể xảy ra trong cùng mili-giây. Một event cũ có thể đến sau một event mới. Khi tính đúng cần biết thứ tự, hãy xem `revision`, sequence number, version DB hoặc cơ chế ordering theo nguồn dữ liệu. Đừng dùng timestamp làm khóa phiên bản duy nhất nếu hợp đồng không bảo đảm điều đó.

### 9.6. Tăng revision trước khi validation hoàn tất

`revision += 1` là một **thay đổi trạng thái**. Nếu tăng revision rồi kiểm tra email/timestamp và ném lỗi, một thao tác thất bại vẫn làm token đang hợp lệ trở thành cũ. Đặt tất cả validation trước bước commit và test rằng **revision không đổi khi bị từ chối**.

### 9.7. Giữ quyền ghi trong mapper/ORM mà không kiểm chứng

Nếu một ORM hoặc serializer có thể tái tạo instance bằng cách ghi tự do các trường mà không dùng ranh giới tạo đối tượng, nó có thể khôi phục `emailVerifiedAtMs` lớn hơn `updatedAtMs`. Constructor tạo hồ sơ mới của `EmailProfile` **không đủ** để khôi phục hồ sơ đã xác minh: cần cơ chế rehydrate/factory riêng, kiểm tra các invariant và xử lý dữ liệu lịch sử lỗi theo quyết định có chủ sở hữu.

### 9.8. Trộn quy tắc domain với thời điểm I/O

Domain object nên biết các chuyển trạng thái hợp lệ; application service thường biết người dùng nào được phép đổi email, token nào đã xác thực, clock nào đáng tin và transaction nào đang chạy. Đặt `fetch()`, gửi mail và truy vấn DB trực tiếp trong một method thay email có thể khiến trạng thái bị thay đổi dở nếu một thao tác I/O lỗi giữa chừng, đồng thời khiến unit test phức tạp.

## 10. Quy trình kiểm chứng và refactoring theo bằng chứng

Một trình tự thực dụng cho mã có nhiều field mutable:

1. **Lập bản đồ trạng thái.** Liệt kê tất cả field có thể sửa, ai đang sửa chúng, nơi tạo và nơi đọc. Chú ý ORM, reflection, job, event handler, code phát sinh và các đường cấu hình ngoài.
2. **Phát biểu bất biến bằng ngôn ngữ nghiệp vụ.** Điều gì đúng cho từng field? Quan hệ giữa chúng là gì? Khi đổi email có phải bỏ xác minh không? Revision có tăng cho no-op không?
3. **Định nghĩa ý nghĩa thời gian.** Phân biệt event/processing/commit time, timezone hoặc đơn vị; quy định cách giải quyết sự kiện đến muộn và đồng hồ đi lùi. Quy tắc này phải có nguồn nghiệp vụ hoặc kiến trúc được xác nhận.
4. **Ghi trạng thái và đường gọi hiện có bằng test.** Kiểm tra tình huống hợp lệ, giá trị biên, thao tác bị từ chối, snapshot sau lỗi, các trạng thái chuyển tiếp. Nếu đang có caller lách setter, phải phân loại đó là lỗi cần chặn hay hợp đồng đang được sử dụng.
5. **Chọn owner và API có ý định.** Đưa thay đổi các field liên quan về một action, hàm chuyển state thuần hoặc reducer. Tránh đặt tên chung `setData` hay tạo một lớp chỉ gồm setter tự do.
6. **Bảo đảm cập nhật ở cấp instance.** Kiểm tra trước khi ghi, không để reference mutable bị phơi bày, không đặt `await` giữa các phép gán phụ thuộc nhau. Dùng một timestamp nhất quán khi một hành động có chung mốc thời gian.
7. **Bảo đảm cập nhật ở cấp lưu trữ.** Nếu có nhiều request, chọn transaction/version check/CAS phù hợp, xử lý conflict và idempotency. Xác định việc phát sự kiện hoặc gửi email liên quan khi DB ghi thất bại.
8. **Di chuyển từng caller và đối chiếu.** Giữ public API cần tương thích khi có thể; cập nhật những lối ghi cũ, mapper và test. Không để hai nguồn sự thật cùng tồn tại trong thời gian dài.
9. **Đánh giá hiệu quả.** Khi thay chính sách reset xác minh hoặc sửa thời gian, có còn phải sửa nhiều nơi không? Các lỗi trạng thái không hợp lệ có được phát hiện sớm hơn không? Chi phí hiểu luồng và kiểm thử có giảm không?

Khi chỉ cần một bản ghi bất biến, có thể chọn `Readonly` value object và tạo snapshot mới cho mỗi lần sửa thay vì mutable class. Khi có tập lệnh chuyển trạng thái đáng kể và trạng thái bền vững, một entity có API đóng gói như `EmailProfile` có thể dễ lập luận hơn. **Chọn kỹ thuật theo lý do thay đổi và quy tắc**, không theo sở thích “mọi thứ phải immutable” hoặc “mọi thứ phải là class”.

### Chỉ số dùng để ưu tiên điều tra, không để kết luận máy móc

| Tín hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Nhiều nơi viết `emailVerifiedAtMs` | Invariant có thể phân tán | Một số đường ghi có thể là migration hợp lệ |
| Nhiều lỗi xác minh email cũ | Có thể thiếu kiểm tra phiên bản và trạng thái hiện tại | Phải phân tích nguyên nhân, token và quy trình gửi |
| `updatedAtMs` giảm trong log | Thời gian/clock hoặc xử lý sự kiện có vấn đề | Có thể timestamp đại diện cho event time, không phải commit time |
| Xung đột version hoặc retries tăng | Có thể có tranh chấp cập nhật hoặc traffic cao | Không tự chứng minh domain model sai |
| Sửa một rule phải thay nhiều controller/job | Nguy cơ Shotgun Surgery | Cần xem các ranh giới input, domain và DB có trách nhiệm khác nhau không |
| Độ bao phủ test cao | Có thể bảo vệ nhiều đường gọi | Không chứng minh đã test những bất biến quan trọng |

Một hệ thống có ít phép gán nhưng sai một mốc thời gian xác minh vẫn có thể có lỗi nghiêm trọng; một bộ xử lý dữ liệu hiệu năng cao có hàng triệu phép gán hợp lệ có thể không cần refactoring. **Bằng chứng về sai sót và chi phí duy trì quan trọng hơn số lần gán.**

## 11. Bài tập kiểm chứng theo tình huống

**Tình huống A — token xác minh đến muộn.** Khách hàng nhận email xác minh cho A, đổi sang B rồi bấm link xác minh A. Worker còn giữ reference đến đối tượng cũ chứa A. Vì sao chỉ so sánh `expectedEmail === profile.email` trên object cũ không đủ?

Gợi ý: object cũ không phản ánh dữ liệu mới nhất trong database. Cần kiểm tra tại thời điểm commit với trạng thái hiện tại và version ở repository; phải xác thực token/identity riêng. Nếu request bắt đầu trước khi email đổi, phản hồi vẫn có thể đến sau.

**Tình huống B — hai cập nhật cùng mili-giây.** Người dùng đổi email từ A sang B, rồi sang C trong cùng một mili-giây. Có thể dùng `updatedAtMs` làm version duy nhất không?

Gợi ý: không, nếu hai thay đổi cùng timestamp mà khác trạng thái. `revision` tăng cho mỗi thay đổi có hiệu lực, và repository dùng version check để ngăn ghi đè.

**Tình huống C — no-op và timestamp.** Người dùng lưu lại email đã chuẩn hóa không đổi lúc 1500, trong khi profile được cập nhật lúc 1200. Có cần xóa `emailVerifiedAtMs` và tăng revision không?

Gợi ý: theo hợp đồng của bài, không. Thay đổi không thực sự xảy ra, nên giữ xác minh, `updatedAtMs` và revision; nhưng timestamp đầu vào vẫn phải hợp lệ. Nếu hệ thống muốn ghi thời điểm thao tác UI, có thể thêm audit log với ngữ nghĩa khác.

**Tình huống D — đổi nhiều field bằng setter.** Một controller gọi `setEmail(B)`, tiếp đó gọi `setVerifiedAt(null)` và `setRevision(8)`. Request gặp lỗi giữa ba lệnh. Làm sao tránh trạng thái dở?

Gợi ý: cung cấp `changeEmail(B, atMs)` có kiểm tra trước và một thao tác commit trong object. Nếu có lưu nhiều bản ghi, bổ sung transaction. Không dựa vào giả định caller luôn gọi đủ ba setter.

**Tình huống E — dữ liệu lịch sử không hợp lệ.** Bản ghi cũ có `verifiedAtMs=2200` nhưng `updatedAtMs=2000`. Factory mới từ chối. Có nên âm thầm đổi `updatedAtMs=2200` để tiếp tục không?

Gợi ý: chưa. Xác minh ý nghĩa các timestamp, nguồn dữ liệu, log và chính sách xử lý lịch sử; có thể cần migration hay cách biểu diễn khác. Tự sửa silent có thể làm sai audit.

**Tình huống F — cache dùng chung.** Hai component UI cùng cầm một object profile; component thứ nhất sửa trực tiếp `profile.email`, component thứ hai đang dựa trên `emailVerifiedAtMs`. Có thể xảy ra điều gì?

Gợi ý: component thứ hai có thể thấy quan hệ field sai; cơ chế render có thể không biết object đã đổi. Có thể chuyển sang immutable snapshot, reducer hoặc một store có action rõ và thông báo thay đổi theo đúng framework đang dùng.

**Tình huống G — xác minh đã hoàn thành nhưng DB ghi lỗi.** Service gửi sự kiện “email verified” trước khi ghi bản ghi profile. DB trả conflict do revision thay đổi. Khách hàng nhận thông báo đã xác minh nhưng state vẫn là chưa xác minh. Cách xử lý nào nên được cân nhắc?

Gợi ý: phát sự kiện sau khi commit thành công, hoặc dùng transactional outbox phù hợp, rồi xử lý worker idempotent. Retry phải kiểm tra token và revision lại; không coi việc method trên instance chạy thành công là giao dịch toàn hệ thống đã cam kết.

**Tình huống H — hai yêu cầu thay email đồng thời.** Cả hai request nạp revision 5 rồi đổi sang B và C. Domain object nào cũng tăng lên 6 và hợp lệ. Vì sao vẫn cần điều kiện `WHERE revision = 5` khi ghi?

Gợi ý: nếu ghi không điều kiện, lần lưu cuối sẽ đè lần trước dù cả hai request đã báo thành công. Kiểm tra version ở DB ngăn một trường hợp lost update; sau conflict cần quyết định chính sách retry hoặc báo người dùng.

## 12. Checklist: bất biến, thời điểm, quan hệ

- **Bất biến:** đã liệt kê điều kiện từng field và điều kiện giữa các field có thể thay đổi cùng nhau chưa?
- **Thao tác:** các lệnh ghi có biểu đạt một ý định nghiệp vụ và kiểm tra hết tiền điều kiện trước khi cập nhật không?
- **Thời gian:** các timestamp mang nghĩa event, processing hay committed time? Chúng có cùng đơn vị và mốc tham chiếu không?
- **Thứ tự:** khi hai thay đổi có cùng timestamp hoặc callback đến muộn, version/sequence có giúp phân biệt không?
- **Bản sao:** getter hoặc snapshot có để lộ mutable reference vào dữ liệu nội bộ không?
- **Lỗi:** đầu vào sai, sự kiện stale hay version overflow có giữ nguyên trạng thái và không tăng revision không?
- **No-op:** thao tác không đổi dữ liệu có quy tắc rõ về revision, updatedAt và side effect không?
- **Cạnh tranh:** nếu hai request nạp cùng một version, repository có phát hiện conflict tại bước lưu không?
- **Ranh giới:** xác thực token, quyền truy cập, input runtime, lưu trữ, retry và phát sự kiện có nằm đúng tầng chịu trách nhiệm không?
- **Tương thích:** đã xem xét caller, ORM, DTO, dữ liệu lịch sử và các đường ghi cũ trước khi thu hẹp API chưa?
- **Bằng chứng:** test và lịch sử lỗi có chỉ ra rủi ro cụ thể được giảm nhờ refactoring không?

**Điểm cần nhớ:** Với Mutable Data, tính hợp lệ không chỉ là “mỗi field có đúng kiểu”. Ta phải kiểm tra **các field có còn đúng cùng nhau không**, **mốc thời gian nào được dùng** và **bản cập nhật đang dựa trên phiên bản trạng thái nào**. Đóng gói hành động, snapshot có chủ đích và kiểm chứng tại điểm commit giúp giảm cập nhật dở, sự kiện cũ và dữ liệu lệch nhau; còn transaction, quyền và kiểm thử tích hợp tiếp tục bảo vệ những ranh giới ngoài đối tượng.
